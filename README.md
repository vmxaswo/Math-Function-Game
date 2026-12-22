# 그래프 방어선

함수 그래프를 마우스로 눌러 조준하고, 떼어서 쏘며, y축을 지키는 디펜스 게임.
자세한 설계는 [CLAUDE.md](CLAUDE.md)에 있다.

같은 저장소의 다른 게임: [수직선 위의 총잡이](math_shooter/README.md) (2D 횡스크롤 총게임)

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
| 누르고 끌기 | 그래프가 마우스 쪽으로 모양을 바꾼다 |
| 떼기 | 발사 |
| 휠 | 그래프를 위아래로 옮긴다 |
| 1~4 | 함수 바꾸기 |
| Q / W | 미분 / 적분 고르기 (다시 누르면 취소) |

## 고치기

- 체력, 속도, 피해량: `config.py`
- 웨이브마다 나오는 적의 종류와 수: `waves.py`

## 테스트

```bash
python -m unittest discover tests
```

플레이 기록은 `records/play_log.csv`에 쌓인다 (별명만 저장하며 깃에는 올리지 않는다).
