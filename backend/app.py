from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Response, status
from pydantic import ValidationError
from .schemas import ErrorMsg, Join, DirectChat, BroadcastChat
from .rooms import RoomManager

app = FastAPI(title="SyncTube")
manager = RoomManager()  # RoomManager to get rooms for user


@app.get("/healthcheck")
async def healthcheck(response:Response):
    response.status_code = status.HTTP_200_OK
    return {"status": "ok"}


@app.websocket("/ws/{room_id}")
async def ws_endpoint(ws: WebSocket, room_id: str):
    # standard WebSocket syntax to accept
    await ws.accept()
    room = await manager.get_or_create_room(room_id)
    conn = None
    try:
        try:
            data = await ws.receive_json()
        except Exception as e:
            err = ErrorMsg(code="INVALID_JSON", message=str(e)).model_dump()
            await ws.send_json(err)
            await ws.close()
            return

        try:
            join_data = Join(**data)  # data received from a user for the first time should be Join info
        except ValidationError as e:
            err = ErrorMsg(code="VALIDATION", message=str(e)).model_dump()
            await ws.send_json(err)
            await ws.close()
            return
        conn = await room.join(ws, join_data.user_name)  # add user to the room and broadcast join info

        while True:
            try:
                data = await ws.receive_json()  # any subsequent data received from a user
            except WebSocketDisconnect:
                break
            except Exception:
                await conn.enqueue_json(ErrorMsg(code="INVALID_JSON", message="Payload must be JSON").model_dump())
                continue

            if isinstance(data, dict):
                try:
                    if data.get("type") == "DirectChat":
                        from_user = conn.user
                        to_user_name = data.get("to_user")
                        to_user_connection = await room.get_user(to_user_name)
                        text = data.get("text")
                        if to_user_connection:
                            to_user = to_user_connection.user
                            payload = DirectChat(from_user=from_user, to_user=to_user, text=text).model_dump()
                            await to_user_connection.enqueue_json(payload)
                        else:
                            await conn.enqueue_json(ErrorMsg(code="USER_NOT_FOUND", message="Target user not found").model_dump())
                    elif data.get("type") == "BroadcastChat":
                        from_user = conn.user
                        text = data.get("text")
                        payload = BroadcastChat(from_user=from_user, text=text).model_dump()
                        await room.broadcast(payload)
                    else:
                        await conn.enqueue_json(
                            ErrorMsg(
                                code="UNSUPPORTED",
                                message="Only direct message or broadcast chat supported"
                            ).model_dump()
                        )
                        continue
                except Exception:
                    await conn.enqueue_json(ErrorMsg(code="INVALID_JSON", message="Unsupported Payload").model_dump())
                    continue

    except WebSocketDisconnect:
        pass
    finally:
        if conn is not None:
            await room.leave(conn.user.name)
