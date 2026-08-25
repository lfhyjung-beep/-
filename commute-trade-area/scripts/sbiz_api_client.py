#!/usr/bin/env python3
"""
소상공인시장진흥공단 상권정보 API 호출용 얇은 래퍼.

이 API는 발급 경로/버전에 따라 정확한 base URL과 파라미터명이 달라질 수 있다.
`references/sbiz_api_notes.md`를 먼저 읽고, 사용자가 실제로 발급받은 키의
data.go.kr "활용신청 상세" 페이지에 나온 요청 URL과 아래 DEFAULT_BASE_URL /
DEFAULT_ENDPOINT 값이 다르면 그 값으로 고쳐 써라 (또는 환경변수로 덮어써도 된다).

이동시간/길찾기 기능은 이 API에 없다. 여기서는 오직 "상권 품질" 데이터
(업종 밀도, 점포 수, 유동인구 등)만 조회한다.

사용 예:
    export SBIZ_API_KEY="발급받은_서비스키"
    python sbiz_api_client.py --lat 37.5665 --lng 126.9780 --radius 500

    # 정확한 엔드포인트가 다르다는 걸 확인했다면:
    python sbiz_api_client.py --endpoint storeListInRadius --lat 37.5665 --lng 126.9780 --radius 500

    # 임의 파라미터 추가 (업종 코드 등, API 문서에서 확인한 파라미터명 사용):
    python sbiz_api_client.py --lat 37.5665 --lng 126.9780 --radius 500 --param indsLclsCd=I2
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_BASE_URL = "https://apis.data.go.kr/B553077/api/open/sdsc2"
# TODO(확인 필요): 아래 엔드포인트명은 공개 문서 기준 추정치다.
# data.go.kr 마이페이지에서 본인 키의 실제 요청 URL을 확인해 다르면 교체할 것.
DEFAULT_ENDPOINT = "storeListInRadius"


class SbizApiError(Exception):
    pass


def call_sbiz_api(lat=None, lng=None, radius=None, adong_code=None,
                   base_url=None, endpoint=None, extra_params=None,
                   timeout=10):
    """
    소상공인시장진흥공단 상권정보 API를 호출한다.

    실패해도 예외를 삼키지 않고 SbizApiError를 던진다 — 호출부(스킬 워크플로)에서
    "정량 데이터 없음"으로 처리할지 결정하게 한다. 이 함수 자체가 조용히 None을
    반환하면 실패를 놓치기 쉬우므로 일부러 그렇게 만들지 않았다.
    """
    api_key = os.environ.get("SBIZ_API_KEY")
    if not api_key:
        raise SbizApiError(
            "SBIZ_API_KEY 환경변수가 설정되어 있지 않습니다. "
            "코드에 키를 하드코딩하지 말고 환경변수로 전달하세요."
        )

    base_url = base_url or os.environ.get("SBIZ_API_BASE_URL", DEFAULT_BASE_URL)
    endpoint = endpoint or os.environ.get("SBIZ_API_ENDPOINT", DEFAULT_ENDPOINT)

    params = {
        "serviceKey": api_key,
        "type": "json",
    }
    if lat is not None:
        params["cy"] = lat
    if lng is not None:
        params["cx"] = lng
    if radius is not None:
        params["radius"] = radius
    if adong_code is not None:
        params["divId"] = "adongCd"
        params["key"] = adong_code
    if extra_params:
        params.update(extra_params)

    url = f"{base_url.rstrip('/')}/{endpoint}?{urllib.parse.urlencode(params)}"

    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raise SbizApiError(f"HTTP {e.code} 오류: {e.reason} (url={url})") from e
    except urllib.error.URLError as e:
        raise SbizApiError(f"네트워크 오류: {e.reason}") from e

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        # 일부 공공데이터 API는 오류 시 XML을 반환한다 (서비스키 미등록 등).
        raise SbizApiError(
            f"JSON 파싱 실패 — 서비스키 승인 상태나 파라미터를 확인하세요. 응답 원문: {raw[:500]}"
        )

    return data


def parse_extra_params(pairs):
    result = {}
    for pair in pairs or []:
        if "=" not in pair:
            raise ValueError(f"--param은 key=value 형식이어야 합니다: {pair!r}")
        k, v = pair.split("=", 1)
        result[k] = v
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lat", type=float, help="위도 (cy)")
    parser.add_argument("--lng", type=float, help="경도 (cx)")
    parser.add_argument("--radius", type=int, help="반경(m)")
    parser.add_argument("--adong-code", help="행정동 코드로 조회할 경우")
    parser.add_argument("--base-url", help=f"기본값: {DEFAULT_BASE_URL}")
    parser.add_argument("--endpoint", help=f"기본값: {DEFAULT_ENDPOINT}")
    parser.add_argument("--param", action="append", help="추가 파라미터 key=value (반복 가능)")
    args = parser.parse_args()

    try:
        extra = parse_extra_params(args.param)
        data = call_sbiz_api(
            lat=args.lat, lng=args.lng, radius=args.radius,
            adong_code=args.adong_code, base_url=args.base_url,
            endpoint=args.endpoint, extra_params=extra,
        )
    except (SbizApiError, ValueError) as e:
        print(f"[상권정보 API 호출 실패] {e}", file=sys.stderr)
        print("정량 데이터 없이 정성적 근거만으로 진행하세요.", file=sys.stderr)
        sys.exit(1)

    print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
