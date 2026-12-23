from typing import Literal, Optional, Self

from pydantic import BaseModel, Field, model_validator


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


POSE_ACTIONS = ("idle", "walk", "sit", "handstand", "flip", "sleep")


class RuntimePrefs(BaseModel):
    display_name: str = "数字人"
    avatar_file: str = "digital-human.png"
    pose_action: Literal["idle", "walk", "sit", "handstand", "flip", "sleep"] = "idle"
    walk_wanted: bool = False
    walk_speed: float = Field(default=1.2, ge=0.2, le=4.0)
    avatar_scale: float = Field(default=1.0, ge=0.5, le=2.0)
    always_on_top: bool = True
    quote_interval_sec: int = Field(default=5, ge=5, le=300)
    water_remind: bool = True
    head_mode: Literal["latest", "pin", "quote"] = "latest"
    head_pin_text: str = Field(default="", max_length=80)
    head_always_show: bool = True

    @model_validator(mode="after")
    def sync_pose_and_walk(self) -> Self:
        if self.pose_action == "walk":
            self.walk_wanted = True
        elif self.walk_wanted and self.pose_action == "idle":
            self.pose_action = "walk"
            self.walk_wanted = True
        else:
            self.walk_wanted = False
        return self


class RuntimePatch(BaseModel):
    display_name: Optional[str] = Field(default=None, min_length=1, max_length=24)
    avatar_file: Optional[str] = None
    pose_action: Optional[Literal["idle", "walk", "sit", "handstand", "flip", "sleep"]] = None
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


EveryKind = Literal["half_hour", "hour", "day", "week", "month", "year"]


class RecurringIn(BaseModel):
    title: str = Field(min_length=1, max_length=40)
    text: str = Field(default="", max_length=80)
    every: EveryKind = "half_hour"
    minute: int = Field(default=0, ge=0, le=59)
    hour: int = Field(default=9, ge=0, le=23)
    weekday: int = Field(default=0, ge=0, le=6)
    month: int = Field(default=1, ge=1, le=12)
    monthday: int = Field(default=1, ge=1, le=31)
    enabled: bool = True


class RecurringPatch(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=40)
    text: Optional[str] = Field(default=None, max_length=80)
    every: Optional[EveryKind] = None
    minute: Optional[int] = Field(default=None, ge=0, le=59)
    hour: Optional[int] = Field(default=None, ge=0, le=23)
    weekday: Optional[int] = Field(default=None, ge=0, le=6)
    month: Optional[int] = Field(default=None, ge=1, le=12)
    monthday: Optional[int] = Field(default=None, ge=1, le=31)
    enabled: Optional[bool] = None


class RecurringReminder(RecurringIn):
    id: str
    builtin: bool = False
    created_at: str


class JournalSave(BaseModel):
    date: str = ""
    content: str = ""


class JournalAppend(BaseModel):
    date: str = ""
    text: str = Field(min_length=1, max_length=2000)


class JournalNote(BaseModel):
    date: str
    content: str
    path: str
    storage: str
    storage_label: str
    exists: bool
    updated_at: Optional[str] = None
