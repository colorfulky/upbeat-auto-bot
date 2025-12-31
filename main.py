import time
import pyupbit
import os
import requests
from dotenv import load_dotenv
from datetime import datetime

# --- 1. 환경 설정 및 텔레그램 알림 함수 ---
load_dotenv()
access = os.getenv("UPBIT_ACCESS_KEY")
secret = os.getenv("UPBIT_SECRET_KEY")
tele_token = os.getenv("TELEGRAM_TOKEN")
tele_id = os.getenv("TELEGRAM_CHAT_ID")

# 업비트 로그인
upbit = pyupbit.Upbit(access, secret)


def send_message(msg):
    """텔레그램 메시지 전송"""
    try:
        url = f"https://api.telegram.org/bot{tele_token}/sendMessage"
        data = {'chat_id': tele_id, 'text': msg}
        requests.post(url, data=data)
        # 로그가 너무 많아질 수 있으므로 print는 선택적으로 사용
    except Exception as e:
        print(f"[텔레그램 전송 실패] {e}")


# --- 2. 매매 전략 함수 ---

def get_top_coins(limit=5):
    """
    업비트 원화 마켓 중 거래대금 상위 N개 코인을 선정합니다.
    안정성을 위해 거래대금이 많은 메이저 알트코인 위주로 선정합니다.
    """
    try:
        tickers = pyupbit.get_tickers(fiat="KRW")
        dic_volume = {}

        for ticker in tickers:
            # 일봉 기준 데이터 가져오기 (API 요청 제한 고려 0.05초 대기)
            df = pyupbit.get_ohlcv(ticker, interval="day", count=2)
            time.sleep(0.05)
            if df is not None:
                # 전일 거래대금(value) = 거래량 * 가격
                dic_volume[ticker] = df.iloc[-2]['value']

                # 거래대금 내림차순 정렬 후 상위 limit개 리턴
        sorted_tickers = sorted(dic_volume.items(), key=lambda x: x[1], reverse=True)
        top_coins = [x[0] for x in sorted_tickers[:limit]]
        return top_coins
    except Exception as e:
        print(f"상위 코인 조회 실패: {e}")
        return []


def get_target_price(ticker, k=0.5):
    """변동성 돌파 전략 목표가 계산"""
    try:
        df = pyupbit.get_ohlcv(ticker, interval="day", count=2)
        if df is None: return None
        target = df.iloc[0]['close'] + (df.iloc[0]['high'] - df.iloc[0]['low']) * k
        return target
    except:
        return None


def get_ma5(ticker):
    """5일 이동평균선 계산"""
    try:
        df = pyupbit.get_ohlcv(ticker, interval="day", count=6)  # 넉넉히 6일치
        if df is None: return None
        ma5 = df['close'].rolling(5).mean().iloc[-1]
        return ma5
    except:
        return None


def sell_all():
    """보유 중인 모든 코인을 시장가 매도"""
    try:
        balances = upbit.get_balances()
        for b in balances:
            currency = b['currency']
            if currency == "KRW": continue

            ticker = f"KRW-{currency}"
            balance = float(b['balance'])
            current_price = pyupbit.get_current_price(ticker)

            # 최소 주문 금액(5000원) 이상일 때만 매도
            if balance * current_price > 5000:
                upbit.sell_market_order(ticker, balance)
                time.sleep(0.1)
        send_message("💰 [전량 매도 완료] 하루가 지나 포트폴리오를 리셋합니다.")
    except Exception as e:
        print(f"매도 중 에러: {e}")


# --- 3. 메인 실행 루프 ---
def main():
    try:
        send_message("🤖 다중 코인 자동매매 봇이 시작되었습니다.")

        # 설정값
        MAX_COINS = 5  # 분산 투자할 코인 개수
        target_coins = []  # 오늘의 타겟 코인 리스트

        # 봇 시작 시 타겟 코인 설정 (재시작 시 바로 적용 위해)
        target_coins = get_top_coins(MAX_COINS)
        send_message(f"🎯 오늘의 공략 코인: {target_coins}")

        while True:
            now = datetime.now()

            # --- [아침 9시 리셋 로직] ---
            # 9시 0분 0초 ~ 9시 0분 30초 사이에 실행
            if now.hour == 9 and now.minute == 0 and now.second <= 30:
                send_message("🌅 아침 9시입니다. 전량 매도 및 타겟 코인을 재설정합니다.")
                sell_all()
                target_coins = get_top_coins(MAX_COINS)
                send_message(f"🎯 오늘의 새로운 공략 코인: {target_coins}")
                time.sleep(31)  # 중복 실행 방지를 위해 30초 대기

            # --- [매수 로직 Loop] ---
            # 선정된 상위 코인들을 하나씩 순회하며 조건 체크
            for coin in target_coins:
                try:
                    # 1. 내 잔고 확인 (이미 매수한 코인인지 체크)
                    balance = upbit.get_balance(coin)
                    # 현재가 조회
                    current_price = pyupbit.get_current_price(coin)

                    # 이미 보유 중이라면(평가금 5000원 이상) 건너뛰기
                    if balance * current_price > 5000:
                        continue

                    # 2. 지표 조회
                    target_price = get_target_price(coin)
                    ma5 = get_ma5(coin)

                    if target_price is None or ma5 is None:
                        continue

                    # 3. 매수 조건 확인
                    # (현재가 > 목표가) AND (현재가 > 5일이평선)
                    if (current_price > target_price) and (current_price > ma5):

                        # 4. 투자 금액 계산 (남은 원화 / 남은 슬롯 수 아님, 단순 1/N 전략)
                        krw_balance = upbit.get_balance("KRW")

                        # 안전장치: 원화가 최소 5000원 이상 있어야 함
                        if krw_balance > 5000:
                            # 전체 자산 대비 N분할 (단순화를 위해 남은 돈의 일정 비율 사용)
                            # 예: 코인이 5개면, 매번 남은 돈의 일부를 사는게 아니라,
                            # 처음에 정해진 금액만큼 사야하는데, 여기선 간단히
                            # (현재 원화 잔고 / (목표 코인 수 - 현재 보유 코인 수)) 로 계산

                            # 현재 보유중인 코인 갯수 카운트
                            cur_holdings = 0
                            balances = upbit.get_balances()
                            for b in balances:
                                if b['currency'] != 'KRW' and float(b['balance']) * pyupbit.get_current_price(
                                        f"KRW-{b['currency']}") > 5000:
                                    cur_holdings += 1

                            buy_slots_left = MAX_COINS - cur_holdings

                            if buy_slots_left > 0:
                                buy_amount = krw_balance / buy_slots_left
                                # 수수료 고려 99.9%
                                buy_amount = buy_amount * 0.999

                                if buy_amount >= 5000:
                                    upbit.buy_market_order(coin, buy_amount)
                                    send_message(f"⚡ [매수 체결] {coin} / 가격: {current_price}")

                    time.sleep(0.2)  # API 호출 제한 방지 (중요)

                except Exception as inner_e:
                    print(f"[{coin}] 처리 중 에러: {inner_e}")

            time.sleep(1)  # 전체 루프 대기

    except Exception as e:
        send_message(f"❌ 봇 메인 루프 치명적 에러: {e}")
        time.sleep(5)


if __name__ == "__main__":
    main()
