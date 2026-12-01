import asyncio
import os
from uuid import uuid4

import pytest
from fastapi import HTTPException
from motor.motor_asyncio import AsyncIOMotorClient

from cold_chain.adapters.logbook import Logbook

pytestmark = pytest.mark.integration


async def test_parallel_replicas_cannot_overrun_demo_or_global_limits():
    uri = os.environ.get("MONGODB_URI", "mongodb://localhost:27017")
    if "localhost" not in uri and "127.0.0.1" not in uri:
        pytest.skip("Integration test requires local MongoDB")
    clients = [AsyncIOMotorClient(uri) for _ in range(3)]
    database = "demo_contract_" + uuid4().hex
    books = [Logbook(None, "replica") for _ in clients]
    for client, book in zip(clients, books, strict=True):
        book._db = client[database]
    try:
        await books[0]._ensure_indexes()
        results = await asyncio.gather(
            *(books[i % 3].reserve_demo_quota("issue-minute", "network", 1, 10, 60) for i in range(40)),
            return_exceptions=True,
        )
        assert results.count(None) == 10
        assert all(r is None or (isinstance(r, HTTPException) and r.status_code == 429) for r in results)
        assert (await books[0].db.demo_quotas.find_one())["used"] == 10
        results = await asyncio.gather(
            *(books[i % 3].reserve_api_tokens("public-demo", 100_000, 1_000_000) for i in range(40)),
            return_exceptions=True,
        )
        assert results.count(None) == 10
        assert all(r is None or (isinstance(r, HTTPException) and r.status_code == 429) for r in results)
        indexes = await books[0].db.demo_quotas.index_information()
        assert indexes["expires_at_1"]["expireAfterSeconds"] == 0
    finally:
        await clients[0].drop_database(database)
        for client in clients:
            client.close()
