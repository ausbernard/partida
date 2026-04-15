# app/sse.py

from asyncio import Queue
from collections import defaultdict

# household_id → list of queues (one per connected client)
connections: dict[int, list[Queue]] = defaultdict(list)

def subscribe(household_id: int) -> Queue:
    q = Queue()
    connections[household_id].append(q)

    return q

def unsubscribe(household_id: int, q: Queue) -> None:
    connections[household_id].remove(q)

async def broadcast(household_id: int, message: dict) -> None:
    for q in connections[household_id]:
        await q.put(message)