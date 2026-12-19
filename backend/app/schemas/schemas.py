from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


ATCODER_DIFFICULTIES = ["A", "B", "C", "D", "E"]
CODEFORCES_DIFFICULTIES = ["900", "1000", "1100", "1200", "1300", "1400", "1500", "1600"]


def _clean_optional_str(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    cleaned = v.strip()
    return cleaned if cleaned else None


class StudentBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    atcoder_username: Optional[str] = Field(default=None, max_length=80)
    codeforces_username: Optional[str] = Field(default=None, max_length=80)
    codechef_username: Optional[str] = Field(default=None, max_length=80)
    leetcode_username: Optional[str] = Field(default=None, max_length=80)
    email: Optional[str] = Field(default=None, max_length=255)
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Student name cannot be empty.")
        return cleaned

    @field_validator("atcoder_username", "codeforces_username", "codechef_username", "leetcode_username", "email")
    @classmethod
    def clean_optional_fields(cls, v: Optional[str]) -> Optional[str]:
        return _clean_optional_str(v)

    @model_validator(mode="after")
    def require_at_least_one_platform(self):
        if not any([self.atcoder_username, self.codeforces_username, self.codechef_username, self.leetcode_username]):
            raise ValueError("Provide at least one platform username (AtCoder, Codeforces, CodeChef, or LeetCode).")
        return self


class StudentCreate(StudentBase):
    pass


class StudentUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    atcoder_username: Optional[str] = Field(default=None, max_length=80)
    codeforces_username: Optional[str] = Field(default=None, max_length=80)
    codechef_username: Optional[str] = Field(default=None, max_length=80)
    leetcode_username: Optional[str] = Field(default=None, max_length=80)
    email: Optional[str] = Field(default=None, max_length=255)
    is_active: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Student name cannot be empty.")
        return cleaned

    @field_validator("atcoder_username", "codeforces_username", "codechef_username", "leetcode_username", "email")
    @classmethod
    def clean_optional_fields(cls, v: Optional[str]) -> Optional[str]:
        return _clean_optional_str(v)


class StudentResponse(BaseModel):
    id: int
    name: str
    atcoder_username: Optional[str] = None
    codeforces_username: Optional[str] = None
    codechef_username: Optional[str] = None
    leetcode_username: Optional[str] = None
    email: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AtCoderStatOut(BaseModel):
    current_rating: Optional[int] = None
    highest_rating: Optional[int] = None
    total_solved: int = 0
    contest_count: int = 0
    difficulty_statistics: Dict[str, int] = Field(default_factory=dict)
    recent_submissions: List[Dict[str, Any]] = Field(default_factory=list)
    last_error: Optional[str] = None
    last_updated: Optional[datetime] = None

    model_config = {"from_attributes": True}


class CodeforcesStatOut(BaseModel):
    current_rating: Optional[int] = None
    maximum_rating: Optional[int] = None
    current_rank: Optional[str] = None
    maximum_rank: Optional[str] = None
    total_solved: int = 0
    contest_count: int = 0
    difficulty_statistics: Dict[str, int] = Field(default_factory=dict)
    recent_submissions: List[Dict[str, Any]] = Field(default_factory=list)
    last_error: Optional[str] = None
    last_updated: Optional[datetime] = None

    model_config = {"from_attributes": True}


class CodeChefStatOut(BaseModel):
    current_rating: Optional[int] = None
    highest_rating: Optional[int] = None
    stars: Optional[str] = None
    global_rank: Optional[int] = None
    country_rank: Optional[int] = None
    total_solved: int = 0
    contest_count: int = 0
    last_error: Optional[str] = None
    last_updated: Optional[datetime] = None

    model_config = {"from_attributes": True}


class LeetCodeStatOut(BaseModel):
    current_rating: Optional[int] = None
    global_ranking: Optional[int] = None
    attended_contests: int = 0
    total_solved: int = 0
    easy_solved: int = 0
    medium_solved: int = 0
    hard_solved: int = 0
    last_error: Optional[str] = None
    last_updated: Optional[datetime] = None

    model_config = {"from_attributes": True}


class StudentCombinedStats(BaseModel):
    student: StudentResponse
    atcoder: Optional[AtCoderStatOut] = None
    codeforces: Optional[CodeforcesStatOut] = None
    codechef: Optional[CodeChefStatOut] = None
    leetcode: Optional[LeetCodeStatOut] = None
    combined_total_solved: int = 0


class FetchStatsRequest(BaseModel):
    student_ids: Optional[List[int]] = None
    force_refresh: bool = False


class FetchStudentResult(BaseModel):
    student_id: int
    student_name: str
    atcoder_ok: bool
    codeforces_ok: bool
    codechef_ok: bool = True
    leetcode_ok: bool = True
    atcoder_error: Optional[str] = None
    codeforces_error: Optional[str] = None
    codechef_error: Optional[str] = None
    leetcode_error: Optional[str] = None


class FetchStatsResponse(BaseModel):
    generated_at: datetime
    processed_count: int
    results: List[FetchStudentResult]
    stats: List[StudentCombinedStats]


class TargetCreate(BaseModel):
    student_id: int
    platform: Literal["atcoder", "codeforces"]
    difficulty: str
    target_count: int = Field(..., ge=0, le=10000)

    @model_validator(mode="after")
    def validate_difficulty_for_platform(self):
        if self.platform == "atcoder" and self.difficulty not in ATCODER_DIFFICULTIES:
            raise ValueError(f"AtCoder difficulty must be one of {ATCODER_DIFFICULTIES}")
        if self.platform == "codeforces" and self.difficulty not in CODEFORCES_DIFFICULTIES:
            raise ValueError(f"Codeforces difficulty must be one of {CODEFORCES_DIFFICULTIES}")
        return self


class TargetUpdate(BaseModel):
    target_count: int = Field(..., ge=0, le=10000)


class TargetBulkItem(BaseModel):
    platform: Literal["atcoder", "codeforces"]
    difficulty: str
    target_count: int = Field(..., ge=0, le=10000)

    @model_validator(mode="after")
    def validate_difficulty_for_platform(self):
        if self.platform == "atcoder" and self.difficulty not in ATCODER_DIFFICULTIES:
            raise ValueError(f"AtCoder difficulty must be one of {ATCODER_DIFFICULTIES}")
        if self.platform == "codeforces" and self.difficulty not in CODEFORCES_DIFFICULTIES:
            raise ValueError(f"Codeforces difficulty must be one of {CODEFORCES_DIFFICULTIES}")
        return self


class TargetBulkUpsert(BaseModel):
    student_ids: List[int] = Field(..., min_length=1)
    targets: List[TargetBulkItem] = Field(..., min_length=1)


class TargetProgressOut(BaseModel):
    id: int
    student_id: int
    student_name: str
    platform: Literal["atcoder", "codeforces"]
    difficulty: str
    target_count: int
    actual_solved: int
    remaining: int
    completion_pct: float
    status: Literal["achieved", "ongoing", "low"]


class ExportExcelRequest(BaseModel):
    student_ids: Optional[List[int]] = None
    export_date: Optional[str] = None
    include_sheets: Optional[List[str]] = None


def _validate_non_negative_diff_map(v: Optional[Dict[str, int]]) -> Optional[Dict[str, int]]:
    if v is None:
        return None
    cleaned: Dict[str, int] = {}
    for k, count in v.items():
        if count is None or int(count) < 0:
            raise ValueError(f"Difficulty count for '{k}' must be a non-negative integer.")
        cleaned[str(k)] = int(count)
    return cleaned


class ManualAtCoderStatUpdate(BaseModel):
    current_rating: Optional[int] = Field(default=None, ge=0)
    highest_rating: Optional[int] = Field(default=None, ge=0)
    total_solved: Optional[int] = Field(default=None, ge=0)
    difficulty_statistics: Optional[Dict[str, int]] = None

    @field_validator("difficulty_statistics")
    @classmethod
    def validate_diff(cls, v: Optional[Dict[str, int]]) -> Optional[Dict[str, int]]:
        return _validate_non_negative_diff_map(v)


class ManualCodeforcesStatUpdate(BaseModel):
    current_rating: Optional[int] = Field(default=None, ge=0)
    maximum_rating: Optional[int] = Field(default=None, ge=0)
    current_rank: Optional[str] = Field(default=None, max_length=60)
    maximum_rank: Optional[str] = Field(default=None, max_length=60)
    total_solved: Optional[int] = Field(default=None, ge=0)
    difficulty_statistics: Optional[Dict[str, int]] = None

    @field_validator("difficulty_statistics")
    @classmethod
    def validate_diff(cls, v: Optional[Dict[str, int]]) -> Optional[Dict[str, int]]:
        return _validate_non_negative_diff_map(v)


class ManualCodeChefStatUpdate(BaseModel):
    current_rating: Optional[int] = Field(default=None, ge=0)
    highest_rating: Optional[int] = Field(default=None, ge=0)
    stars: Optional[str] = Field(default=None, max_length=20)
    total_solved: Optional[int] = Field(default=None, ge=0)


class ManualLeetCodeStatUpdate(BaseModel):
    current_rating: Optional[int] = Field(default=None, ge=0)
    total_solved: Optional[int] = Field(default=None, ge=0)
    easy_solved: Optional[int] = Field(default=None, ge=0)
    medium_solved: Optional[int] = Field(default=None, ge=0)
    hard_solved: Optional[int] = Field(default=None, ge=0)


class ManualStatsUpdate(BaseModel):
    atcoder: Optional[ManualAtCoderStatUpdate] = None
    codeforces: Optional[ManualCodeforcesStatUpdate] = None
    codechef: Optional[ManualCodeChefStatUpdate] = None
    leetcode: Optional[ManualLeetCodeStatUpdate] = None
