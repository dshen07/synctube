from fastapi.testclient import TestClient
from backend.app import app

client = TestClient(app)


def test_bad_join():
    with client.websocket_connect('/ws/room1') as ws:
        bad_join_payload = {
            "type": "Bad Join",
            "user_name": "None"
        }
        ws.send_json(bad_join_payload)
        response = ws.receive_json()
        assert response["type"] == "ErrorMsg"
        assert response["code"] == "VALIDATION"
        ws.close()

def test_join_room():
    with client.websocket_connect("/ws/room1") as ws:
        join_payload = {
            "type": "Join",
            "user_name": "client1"
        }
        ws.send_json(join_payload)
        
        # Wait for the broadcast message that confirms the user joined
        response = ws.receive_json()
        assert response["type"] == "User"
        assert "client1" in response["name"]
        
        # Send a close message to gracefully close the connection
        ws.close()


def test_join_and_broadcast():
    """Test joining a room and sending a broadcast message"""
    with client.websocket_connect("/ws/room1") as ws:
        # Join the room
        join_payload = {
            "type": "Join",
            "user_name": "broadcaster"
        }
        ws.send_json(join_payload)
        
        # Wait for join confirmation
        response = ws.receive_json()
        assert response["type"] == "User"
        
        with client.websocket_connect("/ws/room1") as ws2:
            ws2.send_json(join_payload)
            response = ws2.receive_json()
            assert response["type"] == "User"
            assert response["name"] == "broadcaster#1"

            # Send a broadcast message
            broadcast_payload = {
                "type": "BroadcastChat",
                "text": "Hello everyone!"
            }
            ws.send_json(broadcast_payload)

            # Wait for the broadcast response
            response = ws.receive_json()
            assert response["type"] == "User"
            assert response["name"] == "broadcaster#1"

            response = ws.receive_json()
            assert response["type"] == "BroadcastChat"
            assert response["text"] == "Hello everyone!"

            response = ws2.receive_json()
            assert response["type"] == "BroadcastChat"
            assert response["text"] == "Hello everyone!"
            ws2.close()
        ws.close()

def test_bad_message_type():
    with client.websocket_connect('/ws/room1') as ws:
        with client.websocket_connect('/ws/room1') as ws2:
            join_payload_client1 = {
                "type": "Join",
                "user_name": "client1"
            }

            ws.send_json(join_payload_client1)
            response = ws.receive_json()
            assert response["type"] == "User"
            assert response["name"] == "client1"

            join_payload_client2 = {
                "type": "Join",
                "user_name": "client2"
            }

            ws2.send_json(join_payload_client2)
            response = ws2.receive_json()

            assert response["type"] == "User"
            assert response["name"] == "client2"

            direct_message_payload = {
                "type": "DirectChat",
                "from_user": "client1",
                "to_user": "client2",
                "text": "Hi!"
            }

            ws.send_json(direct_message_payload)

            response = ws2.receive_json()
            assert response["type"] == "DirectChat"

            ws2.close()
        ws.close()

