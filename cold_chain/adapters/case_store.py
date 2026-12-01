"""Mongo case snapshots with optimistic writes and expiring execution leases."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from pymongo import ReturnDocument


class CaseConflict(RuntimeError):
    pass


class CaseStore:
    def __init__(self, db):
        self.db = db

    async def create(self, case):
        await self.db.cases.insert_one({**case, "_id": case["id"]})

    async def get(self, case_id):
        doc = await self.db.cases.find_one({"_id": case_id})
        if doc:
            doc.pop("_id", None)
        return doc

    async def save(self, case):
        version = case["version"]
        updated = {**case, "version": version + 1}
        result = await self.db.cases.replace_one(
            {"_id": case["id"], "version": version}, {**updated, "_id": case["id"]}
        )
        if result.modified_count != 1:
            raise CaseConflict("The case was updated by another reviewer. Refresh and retry.")
        case["version"] += 1

    async def acquire(self, case_id):
        stamp = datetime.now(UTC)
        lease = str(uuid4())
        doc = await self.db.cases.find_one_and_update(
            {"_id": case_id, "$or": [{"lease_until": {"$lte": stamp}}, {"lease_until": {"$exists": False}}]},
            {"$set": {"lease": lease, "lease_until": stamp + timedelta(seconds=90)}, "$inc": {"version": 1}},
            return_document=ReturnDocument.AFTER,
        )
        if not doc:
            raise CaseConflict("This case is being processed. Refresh in a moment.")
        doc.pop("_id", None)
        return doc

    async def release(self, case):
        await self.db.cases.update_one(
            {"_id": case["id"], "lease": case.get("lease")}, {"$unset": {"lease": "", "lease_until": ""}}
        )

    async def queue(self, owner=None):
        query = (
            {"owner": owner}
            if owner
            else {
                "stage": {
                    "$in": ["confirm_evidence", "awaiting_evidence", "awaiting_approval", "awaiting_second_signoff"]
                }
            }
        )
        projection = {
            "_id": 0,
            "id": 1,
            "stage": 1,
            "version": 1,
            "created_at": 1,
            "updated_at": 1,
            "due_at": 1,
            "checkpoint": 1,
            "evidence.product": 1,
            "evidence.jurisdiction": 1,
            "assessment": 1,
        }
        return await self.db.cases.find(query, projection).sort("created_at", -1).limit(100).to_list(length=100)
