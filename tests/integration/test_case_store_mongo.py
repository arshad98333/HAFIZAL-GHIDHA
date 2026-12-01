import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from motor.motor_asyncio import AsyncIOMotorClient

from cold_chain.adapters.case_store import CaseConflict, CaseStore
from cold_chain.domain.cases import CaseInput, new_case

pytestmark = pytest.mark.integration


async def test_mongo_resume_compare_and_swap_and_expired_lease():
    uri = os.environ.get("MONGODB_URI", "mongodb://localhost:27017")
    if "localhost" not in uri and "127.0.0.1" not in uri:
        pytest.skip("Integration test requires local MongoDB")
    client = AsyncIOMotorClient(uri)
    db = client["case_contract_" + uuid4().hex]
    try:
        store = CaseStore(db)
        case = new_case(CaseInput(product="chilled_dairy", jurisdiction="AE"), "test-owner")
        await store.create(case)
        leased = await store.acquire(case["id"])
        with pytest.raises(CaseConflict):
            await store.acquire(case["id"])
        with pytest.raises(CaseConflict):
            await store.save(case)
        await db.cases.update_one(
            {"_id": case["id"]}, {"$set": {"lease_until": datetime.now(UTC) - timedelta(seconds=1)}}
        )
        recovered = await CaseStore(db).acquire(case["id"])
        assert recovered["lease"] != leased["lease"]
        await store.release(leased)
        assert (await store.get(case["id"]))["lease"] == recovered["lease"]
        await store.release(recovered)
        assert "lease" not in await store.get(case["id"])
    finally:
        await client.drop_database(db.name)
        client.close()
