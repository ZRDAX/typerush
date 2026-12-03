import json
from uuid import UUID

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from backend.app.core.auth import verify_supabase_token
from backend.app.core.config import get_settings
from backend.app.core.supabase_rest import SupabaseRest
from backend.app.websocket.manager import multiplayer_manager
from typerush_core.generator import text_generator

router = APIRouter(tags=["multiplayer"])
_PROTOCOL = "typerush"


def _bearer_token(websocket: WebSocket) -> str | None:
    for protocol in websocket.scope.get("subprotocols", []):
        if protocol.startswith("bearer."):
            return protocol[7:]
    return None


@router.websocket("/api/v1/rooms/{room_id}/ws")
async def room_websocket(websocket: WebSocket, room_id: UUID) -> None:
    settings = get_settings()
    token = _bearer_token(websocket)
    if not token:
        await websocket.close(code=4401, reason="Authentication required")
        return
    try:
        # Validate the token once for membership checks, then build a per-user RLS request.
        user = await verify_supabase_token(token, settings)
        rest = SupabaseRest(settings, user)
        try:
            # Mesmo resumo da tela da sala: já traz o nome de cada jogador.
            room = await rest.rpc("room_get", payload={"p_room_id": str(room_id)})
        except HTTPException as exc:
            raise PermissionError("room_not_found") from exc
        if not room:
            raise PermissionError("room_not_found")
        if room.get("status") not in {"starting", "in_game"}:
            raise PermissionError("room_not_started")
        members = [member for member in room.get("members") or [] if member.get("is_ready")]
        member_ids = [str(member["user_id"]) for member in members]
        if len(member_ids) < 2 or str(user.id) not in member_ids:
            raise PermissionError("room_membership_required")
        names = {
            str(member["user_id"]): member.get("display_name") or member.get("username") or ""
            for member in members
        }
        # O texto da corrida segue o nível que o anfitrião escolheu ao criar a sala.
        text = text_generator(
            room.get("difficulty") or "medium", mode=room.get("text_mode") or "sentences"
        ).generate()
    except PermissionError as exc:
        await websocket.close(code=4403, reason=str(exc))
        return
    except Exception:
        await websocket.close(code=1011, reason="Multiplayer service unavailable")
        return

    await websocket.accept(subprotocol=_PROTOCOL)
    await multiplayer_manager.connect(
        room_id,
        user.id,
        websocket,
        member_ids=member_ids,
        text=text,
        names=names,
        user=user,
    )
    try:
        while True:
            message = await websocket.receive_text()
            if len(message) > 256:
                await websocket.send_json({"type": "input_rejected", "reason": "message_too_large"})
                continue
            try:
                event = json.loads(message)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "input_rejected", "reason": "invalid_json"})
                continue
            if not isinstance(event, dict) or type(event.get("seq")) is not int:
                await websocket.send_json({"type": "input_rejected", "reason": "invalid_event"})
                continue
            sequence = event["seq"]
            if sequence < 0:
                await websocket.send_json({"type": "input_rejected", "reason": "invalid_sequence"})
                continue
            if event.get("type") == "key" and set(event) == {"type", "seq", "key"}:
                key = event.get("key")
                if not isinstance(key, str) or len(key) != 1 or not key.isprintable():
                    await websocket.send_json({"type": "input_rejected", "reason": "invalid_key"})
                    continue
                response = await multiplayer_manager.handle_input(
                    room_id,
                    user.id,
                    sequence=sequence,
                    action="key",
                    key=key,
                )
            elif event.get("type") == "backspace" and set(event) == {"type", "seq"}:
                response = await multiplayer_manager.handle_input(
                    room_id,
                    user.id,
                    sequence=sequence,
                    action="backspace",
                    key=None,
                )
            else:
                await websocket.send_json({"type": "input_rejected", "reason": "unsupported_event"})
                continue
            if response["type"] == "input_rejected":
                await websocket.send_json(response)
    except WebSocketDisconnect:
        pass
    finally:
        await multiplayer_manager.disconnect(room_id, user.id, websocket)
