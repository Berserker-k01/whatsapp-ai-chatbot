from typing import Dict

from pydantic import BaseModel


class SettingsResponse(BaseModel):
    settings: Dict[str, str]


class SettingUpdateRequest(BaseModel):
    value: str
