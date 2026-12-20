"""Storage & SNS adapters supporting both live AWS DynamoDB/SNS and local atomic memory."""

from __future__ import annotations

import copy
import json
import os
import threading
import uuid
from decimal import Decimal
from typing import Any, Dict, List, Optional

from .seed_data import utc_now_iso


class ConflictError(Exception):
    """Raised when an atomic conditional write fails (e.g., concurrent claim)."""

    def __init__(self, message: str, current_item: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.current_item = current_item


class NotFoundError(Exception):
    """Raised when a shelter or donation record does not exist."""


def _to_decimal(obj: Any) -> Any:
    if isinstance(obj, float):
        return Decimal(str(obj))
    if isinstance(obj, dict):
        return {k: _to_decimal(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_to_decimal(v) for v in obj]
    return obj


def _from_decimal(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return int(obj) if obj % 1 == 0 else float(obj)
    if isinstance(obj, dict):
        return {k: _from_decimal(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_from_decimal(v) for v in obj]
    return obj


class LocalMemoryStore:
    """Thread-safe local replica of DynamoDB tables with real conditional write checks."""

    mode = "local-memory"

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.shelters: Dict[str, Dict[str, Any]] = {}
        self.donations: Dict[str, Dict[str, Any]] = {}
        self.alerts: Dict[str, Dict[str, Any]] = {}
        self.sns_outbox: List[Dict[str, Any]] = []

    def list_shelters(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [copy.deepcopy(v) for v in self.shelters.values()]

    def get_shelter(self, shelter_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            item = self.shelters.get(shelter_id)
            return copy.deepcopy(item) if item else None

    def put_shelter(self, item: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            self.shelters[str(item["shelter_id"])] = copy.deepcopy(item)
            return copy.deepcopy(item)

    def update_shelter(self, shelter_id: str, updates: Dict[str, Any], expected_version: Optional[int] = None) -> Dict[str, Any]:
        with self._lock:
            cur = self.shelters.get(shelter_id)
            if not cur:
                raise NotFoundError(f"Shelter '{shelter_id}' not found.")
            if expected_version is not None and int(cur.get("version", 1)) != int(expected_version):
                raise ConflictError(
                    f"Shelter '{shelter_id}' was updated by another coordinator (expected v{expected_version}, found v{cur.get('version')}).",
                    copy.deepcopy(cur),
                )
            for k, v in updates.items():
                cur[k] = copy.deepcopy(v)
            cur["version"] = int(cur.get("version", 1)) + 1
            cur["updated_at"] = utc_now_iso()
            return copy.deepcopy(cur)

    def list_donations(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [copy.deepcopy(v) for v in self.donations.values()]

    def get_donation(self, donation_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            item = self.donations.get(donation_id)
            return copy.deepcopy(item) if item else None

    def put_donation(self, item: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            self.donations[str(item["donation_id"])] = copy.deepcopy(item)
            return copy.deepcopy(item)

    def atomic_claim_donation(
        self,
        donation_id: str,
        shelter_id: str,
        qty: int,
        volunteer: str,
        expected_version: int,
    ) -> Dict[str, Any]:
        """Atomically reserve qty units from donation and increment shelter fulfillment."""
        if qty <= 0:
            raise ValueError("Claim quantity must be a positive integer.")

        with self._lock:
            don = self.donations.get(donation_id)
            if not don:
                raise NotFoundError(f"Donation '{donation_id}' not found.")
            shl = self.shelters.get(shelter_id)
            if not shl:
                raise NotFoundError(f"Shelter '{shelter_id}' not found.")

            cur_ver = int(don.get("version", 1))
            avail = int(don.get("quantity_available", 0))
            if cur_ver != int(expected_version):
                raise ConflictError(
                    f"Concurrent claim detected on {donation_id}: expected v{expected_version}, current v{cur_ver} ({avail} units left).",
                    copy.deepcopy(don),
                )
            if avail < qty:
                raise ConflictError(
                    f"Insufficient stock on {donation_id}: requested {qty}, only {avail} available.",
                    copy.deepcopy(don),
                )

            now = utc_now_iso()
            claim_id = f"CLM-{uuid.uuid4().hex[:8].upper()}"
            new_avail = avail - qty
            new_status = "claimed" if new_avail == 0 else "partial"
            claim_record = {
                "claim_id": claim_id,
                "shelter_id": shelter_id,
                "shelter_name": shl.get("name", shelter_id),
                "quantity": qty,
                "volunteer": volunteer,
                "claimed_at": now,
            }

            don["quantity_available"] = new_avail
            don["status"] = new_status
            don["version"] = cur_ver + 1
            don["updated_at"] = now
            claims = list(don.get("claims") or [])
            claims.append(claim_record)
            don["claims"] = claims[-25:]

            item_type = str(don["item_type"])
            fulfilled = dict(shl.get("fulfilled") or {})
            fulfilled[item_type] = int(fulfilled.get(item_type, 0)) + qty
            shl["fulfilled"] = fulfilled
            shl["version"] = int(shl.get("version", 1)) + 1
            shl["updated_at"] = now

            return {
                "claim": claim_record,
                "donation": copy.deepcopy(don),
                "shelter": copy.deepcopy(shl),
            }

    def list_alerts(self, limit: int = 40) -> List[Dict[str, Any]]:
        with self._lock:
            items = list(self.alerts.values())
        items.sort(key=lambda a: str(a.get("created_at", "")), reverse=True)
        return [copy.deepcopy(a) for a in items[:limit]]

    def put_alert(self, item: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            self.alerts[str(item["alert_id"])] = copy.deepcopy(item)
            return copy.deepcopy(item)

    def publish_sns(self, subject: str, message: str, payload: Optional[Dict[str, Any]] = None) -> str:
        msg_id = f"local-sns-{uuid.uuid4().hex[:10]}"
        with self._lock:
            self.sns_outbox.append({
                "message_id": msg_id,
                "subject": subject,
                "message": message,
                "payload": payload or {},
                "published_at": utc_now_iso(),
            })
        return msg_id


class DynamoDBStore:
    """Production AWS DynamoDB + SNS adapter using strict ConditionExpressions."""

    mode = "dynamodb"

    def __init__(self) -> None:
        import boto3
        from botocore.exceptions import ClientError

        self._ClientError = ClientError
        self.region = os.environ.get("AWS_REGION", "ap-south-1")
        self.shelters_table_name = os.environ["SHELTERS_TABLE"]
        self.donations_table_name = os.environ["DONATIONS_TABLE"]
        self.alerts_table_name = os.environ["ALERTS_TABLE"]
        self.sns_topic_arn = os.environ.get("SNS_TOPIC_ARN", "")

        ddb = boto3.resource("dynamodb", region_name=self.region)
        self.shelters_table = ddb.Table(self.shelters_table_name)
        self.donations_table = ddb.Table(self.donations_table_name)
        self.alerts_table = ddb.Table(self.alerts_table_name)
        self.sns_client = boto3.client("sns", region_name=self.region) if self.sns_topic_arn else None

    def _scan_all(self, table: Any) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        resp = table.scan()
        items.extend(resp.get("Items", []))
        while "LastEvaluatedKey" in resp:
            resp = table.scan(ExclusiveStartKey=resp["LastEvaluatedKey"])
            items.extend(resp.get("Items", []))
        return [_from_decimal(i) for i in items]

    def list_shelters(self) -> List[Dict[str, Any]]:
        return self._scan_all(self.shelters_table)

    def get_shelter(self, shelter_id: str) -> Optional[Dict[str, Any]]:
        resp = self.shelters_table.get_item(Key={"shelter_id": shelter_id})
        item = resp.get("Item")
        return _from_decimal(item) if item else None

    def put_shelter(self, item: Dict[str, Any]) -> Dict[str, Any]:
        self.shelters_table.put_item(Item=_to_decimal(item))
        return item

    def update_shelter(self, shelter_id: str, updates: Dict[str, Any], expected_version: Optional[int] = None) -> Dict[str, Any]:
        now = utc_now_iso()
        expr_names: Dict[str, str] = {"#ver": "version", "#upd": "updated_at"}
        expr_vals: Dict[str, Any] = {":one": 1, ":upd": now}
        set_parts = ["#ver = #ver + :one", "#upd = :upd"]
        for idx, (k, v) in enumerate(updates.items()):
            nk = f"#f{idx}"
            vk = f":v{idx}"
            expr_names[nk] = k
            expr_vals[vk] = _to_decimal(v)
            set_parts.append(f"{nk} = {vk}")

        kwargs: Dict[str, Any] = {
            "Key": {"shelter_id": shelter_id},
            "UpdateExpression": "SET " + ", ".join(set_parts),
            "ExpressionAttributeNames": expr_names,
            "ExpressionAttributeValues": expr_vals,
            "ReturnValues": "ALL_NEW",
        }
        if expected_version is not None:
            kwargs["ConditionExpression"] = "attribute_exists(shelter_id) AND #ver = :exp"
            expr_vals[":exp"] = int(expected_version)
        else:
            kwargs["ConditionExpression"] = "attribute_exists(shelter_id)"

        try:
            resp = self.shelters_table.update_item(**kwargs)
            return _from_decimal(resp["Attributes"])
        except self._ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                cur = self.get_shelter(shelter_id)
                if cur is None:
                    raise NotFoundError(f"Shelter '{shelter_id}' not found.") from exc
                raise ConflictError(
                    f"Shelter '{shelter_id}' changed concurrently (found v{cur.get('version')}).",
                    cur,
                ) from exc
            raise

    def list_donations(self) -> List[Dict[str, Any]]:
        return self._scan_all(self.donations_table)

    def get_donation(self, donation_id: str) -> Optional[Dict[str, Any]]:
        resp = self.donations_table.get_item(Key={"donation_id": donation_id})
        item = resp.get("Item")
        return _from_decimal(item) if item else None

    def put_donation(self, item: Dict[str, Any]) -> Dict[str, Any]:
        self.donations_table.put_item(Item=_to_decimal(item))
        return item

    def atomic_claim_donation(
        self,
        donation_id: str,
        shelter_id: str,
        qty: int,
        volunteer: str,
        expected_version: int,
    ) -> Dict[str, Any]:
        if qty <= 0:
            raise ValueError("Claim quantity must be a positive integer.")

        don = self.get_donation(donation_id)
        if not don:
            raise NotFoundError(f"Donation '{donation_id}' not found.")
        shl = self.get_shelter(shelter_id)
        if not shl:
            raise NotFoundError(f"Shelter '{shelter_id}' not found.")

        now = utc_now_iso()
        claim_id = f"CLM-{uuid.uuid4().hex[:8].upper()}"
        next_status = "claimed" if int(don.get("quantity_available", 0)) - qty <= 0 else "partial"
        claim_record = {
            "claim_id": claim_id,
            "shelter_id": shelter_id,
            "shelter_name": shl.get("name", shelter_id),
            "quantity": qty,
            "volunteer": volunteer,
            "claimed_at": now,
        }

        try:
            don_resp = self.donations_table.update_item(
                Key={"donation_id": donation_id},
                ConditionExpression="attribute_exists(donation_id) AND quantity_available >= :qty AND #ver = :exp",
                UpdateExpression=(
                    "SET quantity_available = quantity_available - :qty, "
                    "#ver = #ver + :one, #st = :st, updated_at = :now, "
                    "claims = list_append(if_not_exists(claims, :empty), :claim)"
                ),
                ExpressionAttributeNames={"#ver": "version", "#st": "status"},
                ExpressionAttributeValues={
                    ":qty": qty,
                    ":exp": int(expected_version),
                    ":one": 1,
                    ":st": next_status,
                    ":now": now,
                    ":empty": [],
                    ":claim": [claim_record],
                },
                ReturnValues="ALL_NEW",
            )
        except self._ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                latest = self.get_donation(donation_id)
                avail = int(latest.get("quantity_available", 0)) if latest else 0
                cur_ver = int(latest.get("version", 0)) if latest else 0
                raise ConflictError(
                    f"Concurrent claim blocked on {donation_id}: expected v{expected_version}, found v{cur_ver} ({avail} units left).",
                    latest,
                ) from exc
            raise

        item_type = str(don["item_type"])
        shl_resp = self.shelters_table.update_item(
            Key={"shelter_id": shelter_id},
            UpdateExpression="SET fulfilled.#it = if_not_exists(fulfilled.#it, :zero) + :qty, #ver = #ver + :one, updated_at = :now",
            ExpressionAttributeNames={"#it": item_type, "#ver": "version"},
            ExpressionAttributeValues={":zero": 0, ":qty": qty, ":one": 1, ":now": now},
            ReturnValues="ALL_NEW",
        )

        return {
            "claim": claim_record,
            "donation": _from_decimal(don_resp["Attributes"]),
            "shelter": _from_decimal(shl_resp["Attributes"]),
        }

    def list_alerts(self, limit: int = 40) -> List[Dict[str, Any]]:
        items = self._scan_all(self.alerts_table)
        items.sort(key=lambda a: str(a.get("created_at", "")), reverse=True)
        return items[:limit]

    def put_alert(self, item: Dict[str, Any]) -> Dict[str, Any]:
        self.alerts_table.put_item(Item=_to_decimal(item))
        return item

    def publish_sns(self, subject: str, message: str, payload: Optional[Dict[str, Any]] = None) -> str:
        if not self.sns_client or not self.sns_topic_arn:
            return "sns-not-configured"
        body = message
        if payload:
            body = f"{message}\n\nDetails:\n{json.dumps(payload, indent=2)}"
        resp = self.sns_client.publish(
            TopicArn=self.sns_topic_arn,
            Subject=subject[:99],
            Message=body,
        )
        return str(resp.get("MessageId", ""))


_SINGLETON_STORE: Optional[Any] = None


def get_store() -> Any:
    global _SINGLETON_STORE
    if _SINGLETON_STORE is not None:
        return _SINGLETON_STORE
    backend = os.environ.get("STORAGE_BACKEND", "memory").lower()
    if backend == "dynamodb" and os.environ.get("SHELTERS_TABLE"):
        _SINGLETON_STORE = DynamoDBStore()
    else:
        _SINGLETON_STORE = LocalMemoryStore()
    return _SINGLETON_STORE


def set_store_for_tests(store: Any) -> None:
    global _SINGLETON_STORE
    _SINGLETON_STORE = store
