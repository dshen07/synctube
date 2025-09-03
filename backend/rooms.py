import asyncio
import json
import uuid
from dataclasses import dataclass, field
from fastapi import WebSocket, WebSocketDisconnect

from .schemas import User, BroadcastChat, DirectChat
from typing import Optional, Dict, Union

SEND_QUEUE_MAX = 10


@dataclass
class Connection:
    """
    This is the Connection class used to store both user info and the websocket connection
    the user used to connect to the server. The class keeps a send_queue for any messages pending
    for the user. Worker member variable is an async task used to grab messages from the queue and send them.
    """
    websocket: WebSocket
    user: User
    send_queue: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(SEND_QUEUE_MAX))
    worker: Optional[asyncio.Task] = None
    _closed: bool = False

    async def start_worker(self) -> None:
        """This function starts a worker task every time a connection is established."""
        async def _run(queue):
            try:
                while not self._closed:
                    try:
                        # Use asyncio.wait_for to prevent hanging on closed connections
                        payload = await asyncio.wait_for(queue.get(), timeout=0.5)
                        if not self._closed:
                            await self.websocket.send_text(payload)
                    except asyncio.TimeoutError:
                        continue
                    except Exception:
                        break
            except Exception:
                pass

        self.worker = asyncio.create_task(_run(self.send_queue))

    async def enqueue_json(self, payload: Union[Dict, str], priority: str = "normal") -> None:
        """The function puts payload into sending queue for the connection depending on the priority"""
        if self._closed:
            return
        # if queue is full, we only want to keep waiting if priority is above `low`
        if self.send_queue.full() and priority == "low":
            return
        await self.send_queue.put(json.dumps(payload))

    async def close(self) -> None:
        """This function closes websocket connection and terminates the worker"""
        self._closed = True
        try:
            await self.websocket.close()
        except WebSocketDisconnect:
            pass
        except Exception:
            pass

        if self.worker:
            self.worker.cancel()
            try:
                await self.worker
            except asyncio.CancelledError:
                pass


class Room:
    """
    Room class manages a mapping between the username and its websocket connection.
    It is used to add user, send messages, and broadcast chat across all users.
    """
    def __init__(self, room_id: str):
        self.id = room_id
        self.connections: Dict[str, Connection] = {}
        self._lock = asyncio.Lock()

    def _unique_name(self, name: str) -> str:
        """This function generates a unique name for the user if the name is already taken"""
        existing_names = set([conn.user.name for conn in self.connections.values()])
        if name not in existing_names:
            return name
        counter = 1
        while True:
            new_name = f"{name}#{counter}"
            if new_name not in existing_names:
                return new_name
            counter += 1

    async def get_user(self, user_name: str) -> Optional[Connection]:
        """This function returns the user info for a given user_id"""
        if user_name not in self.connections:
            return None
        return self.connections[user_name]

    async def broadcast(self, payload: Union[Dict, str], priority: str = "normal") -> None:
        """This function broadcasts a message to all users in the room"""
        for conn in self.connections.values():
            await conn.enqueue_json(payload, priority)

    async def join(self, websocket: WebSocket, user_name: str) -> Connection:
        """This function adds a user to the room and broadcasts join info"""
        async with self._lock:
            user_name = self._unique_name(user_name)
            user_id = str(uuid.uuid4())
            new_user = User(id=user_id, name=user_name)
            connection = Connection(websocket, new_user)
            await connection.start_worker()
            self.connections[user_name] = connection

            payload = new_user.model_dump()
            await self.broadcast(payload, priority="low")
            return connection

    async def leave(self, user_name: str) -> None:
        """This function removes a user from the room and closes the connection"""
        async with self._lock:
            if user_name in self.connections:
                connection = self.connections.pop(user_name)
                await connection.close()

    async def send_message(self, from_user: User, to_user: Optional[User], message: str, broadcast: bool) -> None:
        """This function sends a message to a user or broadcasts it to all users"""
        if broadcast:
            broadcast_chat = BroadcastChat(from_user=from_user, text=message).model_dump()
            await self.broadcast(broadcast_chat)
            return
        direct_chat = DirectChat(from_user=from_user, to_user=to_user, text=message).model_dump()
        await self.connections[to_user.id].enqueue_json(direct_chat)

class RoomManager:
    """
    This is the RoomManager class used to manage the rooms for the users.
    It is used to get or create a room for a given room_id.
    """
    def __init__(self):
        self.rooms: Dict[str, Room] = {}
        self._lock = asyncio.Lock()

    async def get_or_create_room(self, room_id: str) -> Room:
        """This function gets or creates a room for a given room_id"""
        async with self._lock:
            if room_id not in self.rooms:
                self.rooms[room_id] = Room(room_id)
            return self.rooms[room_id]









