from typing import Literal, Optional

from pydantic import BaseModel, Field


class SceneContract(BaseModel):
    scene_id: str
    name: str
    description: str
    skill_names: list[str] = Field(min_length=1)
    output_template: str
    output_rules: list[str] = Field(default_factory=list)
    required_context: list[str] = Field(default_factory=list)
    mcp_tools: list[str] = Field(default_factory=list)


class ChatRequest(BaseModel):
    user_message: str
    scene_id: str = "steward"
    conversation_id: Optional[str] = None
    context: dict = Field(default_factory=dict)


class ChatResponse(BaseModel):
    conversation_id: str
    scene_id: str
    backend: str
    skill_names: list[str]
    reply: str
    data: dict = Field(default_factory=dict)


class ReminderIn(BaseModel):
    title: str
    due_at: str
    note: str = ""


class Reminder(ReminderIn):
    id: str
    created_at: str
    done: bool = False


class RuntimePrefs(BaseModel):
    display_name: str = "数字人"
    avatar_file: str = "digital-human.png"
    walk_wanted: bool = False
    walk_speed: float = Field(default=1.2, ge=0.2, le=4.0)
    avatar_scale: float = Field(default=1.0, ge=0.5, le=2.0)
    always_on_top: bool = True
    quote_interval_sec: int = Field(default=5, ge=5, le=300)
    water_remind: bool = True
    head_mode: Literal["latest", "pin", "quote"] = "latest"
    head_pin_text: str = Field(default="", max_length=80)
    head_always_show: bool = True


class RuntimePatch(BaseModel):
    display_name: Optional[str] = Field(default=None, min_length=1, max_length=24)
    avatar_file: Optional[str] = None
    walk_wanted: Optional[bool] = None
    walk_speed: Optional[float] = Field(default=None, ge=0.2, le=4.0)
    avatar_scale: Optional[float] = Field(default=None, ge=0.5, le=2.0)
    always_on_top: Optional[bool] = None
    quote_interval_sec: Optional[int] = Field(default=None, ge=5, le=300)
    water_remind: Optional[bool] = None
    head_mode: Optional[Literal["latest", "pin", "quote"]] = None
    head_pin_text: Optional[str] = Field(default=None, max_length=80)
    head_always_show: Optional[bool] = None


class HeadNoticeIn(BaseModel):
    kind: str = "chat"
    title: str = "消息"
    body: str = ""


class HeadCompleteIn(BaseModel):
    kind: str = "remind"
    id: str = ""
