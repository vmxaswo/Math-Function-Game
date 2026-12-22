# 그래프 방어선

함수 그래프를 마우스로 끌어 조준하고, 놓아서 쏘며, y축을 지키는 디펜스 게임.
자세한 설계는 [CLAUDE.md](CLAUDE.md)에 있다.

## 실행

Python 3.10 이상이 필요하다.

```bash
pip install -r requirements.txt
python main.py
```

`pygame` 설치가 안 되는 최신 파이썬이라면 `pip install pygame-ce`를 대신 써도 된다.

## 조작

| 입력 | 동작 |
|---|---|
| 손잡이 끌기 → 놓기 | 모양을 바꾸고 발사 |
| 손잡이 클릭 | 같은 자리에 다시 발사 |
| 1~4 | 함수 바꾸기 |
| Q / W | 미분 / 적분 고르기 (다시 누르면 취소) |

## 고치기

- 체력, 속도, 피해량: `config.py`
- 적이 나오는 순서와 보스 약점: `waves.py`

## 테스트

```bash
python -m unittest discover tests
```

플레이 기록은 `records/play_log.csv`에 쌓인다 (별명만 저장하며 깃에는 올리지 않는다).
