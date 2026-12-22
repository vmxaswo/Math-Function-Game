"""플레이 기록과 분석. 실명은 저장하지 않고 별명만 쓴다."""
import csv
from datetime import datetime
from pathlib import Path

import config as C
from functions import WEAPONS


class PlayLog:
    def __init__(self):
        self.shots = {key: 0 for key in WEAPONS}      # 함수별 발사 수
        self.hits = {key: 0 for key in WEAPONS}       # 그중 한 명이라도 맞힌 발사 수
        self.best_hits = 0
        self.best_area = 0.0
        self.derivative_kills = 0
        self.degree_ups = 0
        self.damage_by_wave = {}

    def record_shot(self, key, hit_count, area=0.0):
        self.shots[key] += 1
        self.hits[key] += hit_count > 0
        self.best_hits = max(self.best_hits, hit_count)
        self.best_area = max(self.best_area, area)

    def record_damage(self, wave, amount):
        self.damage_by_wave[wave] = self.damage_by_wave.get(wave, 0) + amount

    def accuracy(self, key):
        """명중률(%) = 맞힌 발사 수 ÷ 전체 발사 수 × 100"""
        return 100 * self.hits[key] / self.shots[key] if self.shots[key] else 0.0

    def hardest_wave(self):
        return max(self.damage_by_wave, key=self.damage_by_wave.get, default=None)

    def summary(self):
        """분석 화면에 보여줄 (이름, 값) 목록"""
        wave = self.hardest_wave()
        hardest = f"웨이브 {wave} (-{self.damage_by_wave[wave]})" if wave else "없음"
        return [("한 발 최다 명중", f"{self.best_hits}명"),
                ("가장 큰 적분값", f"{self.best_area:.1f}"),
                ("미분으로 잡은 함수 적", f"{self.derivative_kills}개"),
                ("적분으로 차수를 올린 횟수", f"{self.degree_ups}번"),
                ("피해를 가장 많이 받은 웨이브", hardest)]


def clean_nickname(text):
    """줄바꿈을 없애고 12자로 자른다. 엑셀이 수식으로 읽는 앞글자(=+-@)도 뺀다."""
    return " ".join(text.split()).lstrip("=+-@ ")[:12] or C.DEFAULT_NICKNAME


def to_row(log, nickname, wave, won, hp):
    row = {"시각": datetime.now().strftime("%Y-%m-%d %H:%M"), "별명": clean_nickname(nickname),
           "결과": "승리" if won else "패배", "도달 웨이브": wave, "남은 체력": hp}
    for key, weapon in WEAPONS.items():
        row[f"{weapon.name} 사용"] = log.shots[key]
        row[f"{weapon.name} 명중률"] = round(log.accuracy(key), 1)
    row.update({"한 발 최다 명중": log.best_hits, "가장 큰 적분값": round(log.best_area, 1),
                "미분으로 잡은 함수 적": log.derivative_kills,
                "적분으로 차수 올림": log.degree_ups,
                "피해 최다 웨이브": log.hardest_wave() or ""})
    return row


def set_aside_old_format(path, names):
    """함수 구성이 바뀌어 칸 이름이 달라졌으면 옛 기록 파일의 이름을 바꿔 보관한다."""
    if not path.exists():
        return
    with path.open(encoding="utf-8-sig", newline="") as file:
        old_names = next(csv.reader(file), [])
    if old_names != names:
        path.rename(path.with_name(f"{path.stem}_{datetime.now():%Y%m%d_%H%M%S}.csv"))


def save_csv(row, path=C.RECORD_FILE):
    """한 판을 한 줄로 덧붙인다. utf-8-sig라야 엑셀에서 한글이 안 깨진다."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    set_aside_old_format(path, list(row))
    is_new = not path.exists()
    with path.open("a", newline="", encoding="utf-8" if not is_new else "utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=list(row))
        if is_new:
            writer.writeheader()
        writer.writerow(row)
