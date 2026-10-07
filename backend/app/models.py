from typing import Literal
from pydantic import BaseModel, Field, ConfigDict

class Input(BaseModel):
    model_config = ConfigDict(extra='forbid')

class CourseCreate(Input):
    title: str = Field(min_length=1, max_length=150)
    code: str = Field(default='', max_length=40)
    description: str = Field(default='', max_length=1500)
    assignment_requirements: str = Field(default='', max_length=20000)

class CoursePatch(Input):
    assignment_requirements: str = Field(max_length=20000)

class LessonCreate(Input):
    title: str = Field(min_length=1, max_length=150)

class Ask(Input):
    question: str = Field(min_length=1, max_length=2000)

class PhraseGenerate(Input):
    scene: Literal['classroom','kickoff','progress','discussion','clarification','closing']
    level: Literal['A2','B1','B2','C1','C2'] = 'B1'
    region: Literal['US','UK'] = 'US'
    topic: str = Field(default='', max_length=1000)
    project_context: str = Field(default='', max_length=3000)
    formality: Literal['casual','neutral','formal'] = 'neutral'
    relationship: Literal['new','familiar','professor'] = 'new'

class PhrasePatch(Input):
    en: str | None = Field(default=None, min_length=1, max_length=3000)
    zh: str | None = Field(default=None, max_length=3000)
    simple: str | None = Field(default=None, max_length=3000)
    natural: str | None = Field(default=None, max_length=3000)
    favorite: bool | None = None
    slots: list[str] | None = Field(default=None, max_length=15)

class Role(Input):
    id: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=60)
    responsibility: str = Field(min_length=1, max_length=400)
    style: str = Field(min_length=1, max_length=300)
    voice_id: str = Field(default='', max_length=100)
    accent: str = Field(default='unavailable', max_length=100)
    known_info: str = Field(default='', max_length=1500)
    avatar_id: Literal['leaf','gecko','star'] | None = None

class MeetingCreate(Input):
    course_id: str
    goal: str = Field(min_length=1, max_length=2000)
    practice_kind: Literal['discussion','retell'] = 'discussion'
    shared_facts: str = Field(default='', max_length=3000)
    assignment_requirements: str | None = Field(default=None, max_length=20000)
    responsibility: str = Field(min_length=1, max_length=1200)
    progress: str = Field(default='', max_length=2500)
    task: str = Field(min_length=1, max_length=1500)
    region: Literal['US','UK'] = 'US'
    level: Literal['A2','B1','B2','C1','C2'] = 'B1'
    roles: list[Role] = Field(min_length=2, max_length=2)
    max_turns: int = Field(default=12, ge=4, le=30)
    max_minutes: int = Field(default=15, ge=2, le=45)

class TurnCreate(Input):
    text: str = Field(default='', max_length=5000)
    action: Literal['respond','repeat','rephrase'] = 'respond'
    hint_used: bool = False
    transcript_id: str | None = None

class RetryIssue(Input):
    issue_id: str
    text: str = Field(min_length=1, max_length=3000)
    hint_used: bool = False

class TranscriptPatch(Input):
    text: str = Field(min_length=1, max_length=5000)
    confirmed: Literal[True]

class Synthesize(Input):
    text: str = Field(min_length=1, max_length=5000)
    voice_id: str = Field(min_length=1, max_length=100)
    speed: float = Field(default=1, ge=0.7, le=1.2)
    course_id: str | None = None

class ProfilePatch(Input):
    region: Literal['US','UK'] | None = None
    level: Literal['A2','B1','B2','C1','C2'] | None = None
    companion_id: Literal['leaf','gecko','star'] | None = None
    reduce_motion: bool | None = None
