#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
네이버 지도 시각화 모듈

역할:
- 주소 목록을 네이버 지도에 시각화하는 HTML 파일 생성
- 지하철/인프라 확인이 용이한 인터랙티브 지도 제공
- 주소 → 좌표 변환 (geocoding)
"""

import os
import time
import json
import requests
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from dotenv import load_dotenv

# 프로젝트 루트의 .env 파일 로드
project_root = Path(__file__).parent.parent
load_dotenv(project_root / '.env')


@dataclass
class GeocodedAddress:
    """지오코딩된 주소 정보"""
    address: str
    lat: float
    lng: float
    building_name: Optional[str] = None


class MapVisualizer:
    """네이버 지도 시각화 클래스"""

    def __init__(self):
        self.kakao_api_key = os.getenv('KAKAO_REST_API_KEY')
        self.naver_client_id = os.getenv('NAVER_MAP_CLIENT_ID')

        if not self.kakao_api_key:
            print("[경고] KAKAO_REST_API_KEY가 설정되지 않았습니다. 지오코딩이 제한됩니다.")

        if not self.naver_client_id:
            print("[경고] NAVER_MAP_CLIENT_ID가 설정되지 않았습니다.")
            print("       네이버 클라우드 플랫폼(https://console.ncloud.com)에서 Maps API 키를 발급받으세요.")

    def geocode_addresses(self, addresses: List[str]) -> List[GeocodedAddress]:
        """
        주소 목록을 좌표로 변환

        Args:
            addresses: 도로명 주소 목록

        Returns:
            지오코딩된 주소 목록 (좌표 포함)
        """
        geocoded = []

        if not self.kakao_api_key:
            print("[오류] 카카오 API 키가 없어 지오코딩을 수행할 수 없습니다.")
            return geocoded

        print(f"  [Geocoding] {len(addresses)}개 주소 좌표 변환 중...")

        for idx, addr in enumerate(addresses, 1):
            result = self._geocode_single(addr)
            if result:
                geocoded.append(result)
                if idx % 10 == 0:
                    print(f"    진행: {idx}/{len(addresses)}")
            time.sleep(0.1)  # API 호출 제한

        print(f"  [Geocoding] 완료: {len(geocoded)}/{len(addresses)}개 성공")
        return geocoded

    def _geocode_single(self, address: str) -> Optional[GeocodedAddress]:
        """단일 주소 지오코딩"""
        try:
            # 서울 주소로 확장
            full_addr = address if address.startswith('서울') else f"서울특별시 {address}"

            headers = {'Authorization': f'KakaoAK {self.kakao_api_key}'}
            url = 'https://dapi.kakao.com/v2/local/search/address.json'
            params = {'query': full_addr}

            response = requests.get(url, headers=headers, params=params, timeout=5)

            if response.status_code == 200:
                data = response.json()
                documents = data.get('documents', [])

                if documents:
                    doc = documents[0]

                    # 도로명 주소 정보 우선
                    road_addr = doc.get('road_address')
                    if road_addr:
                        return GeocodedAddress(
                            address=address,
                            lat=float(road_addr.get('y')),
                            lng=float(road_addr.get('x')),
                            building_name=road_addr.get('building_name')
                        )

                    # 지번 주소로 대체
                    return GeocodedAddress(
                        address=address,
                        lat=float(doc.get('y')),
                        lng=float(doc.get('x'))
                    )
        except Exception as e:
            print(f"    [경고] 지오코딩 실패: {address} - {e}")

        return None

    def generate_html(self,
                      geocoded_addresses: List[GeocodedAddress],
                      title: str,
                      output_path: Path) -> Path:
        """
        네이버 지도 시각화 HTML 파일 생성

        Args:
            geocoded_addresses: 지오코딩된 주소 목록
            title: 공고 제목
            output_path: HTML 파일 저장 경로

        Returns:
            생성된 HTML 파일 경로
        """
        if not geocoded_addresses:
            print("[오류] 시각화할 주소가 없습니다.")
            return None

        # 중심점 계산 (평균 좌표)
        center_lat = sum(a.lat for a in geocoded_addresses) / len(geocoded_addresses)
        center_lng = sum(a.lng for a in geocoded_addresses) / len(geocoded_addresses)

        # 마커 데이터 준비
        markers_data = [
            {
                'lat': a.lat,
                'lng': a.lng,
                'address': a.address,
                'building': a.building_name or ''
            }
            for a in geocoded_addresses
        ]

        # HTML 생성
        html_content = self._generate_html_content(
            title=title,
            center_lat=center_lat,
            center_lng=center_lng,
            markers=markers_data,
            naver_client_id=self.naver_client_id or 'YOUR_CLIENT_ID'
        )

        # 파일 저장
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        print(f"  [시각화] HTML 파일 생성: {output_path}")
        return output_path

    def _generate_html_content(self,
                               title: str,
                               center_lat: float,
                               center_lng: float,
                               markers: List[Dict],
                               naver_client_id: str) -> str:
        """HTML 콘텐츠 생성"""

        markers_json = json.dumps(markers, ensure_ascii=False)

        # 네이버 지도 API 사용 HTML (지하철, 교통 레이어 포함)
        html = f'''<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title} - 임대주택 위치</title>
    <script src="https://oapi.map.naver.com/openapi/v3/maps.js?ncpClientId={naver_client_id}&submodules=geocoder"></script>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: 'Malgun Gothic', sans-serif;
        }}
        #header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 15px 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
        }}
        #header h1 {{
            font-size: 18px;
            font-weight: 600;
        }}
        #header .info {{
            font-size: 14px;
            opacity: 0.9;
        }}
        #map {{
            width: 100%;
            height: calc(100vh - 120px);
        }}
        #controls {{
            background: #f8f9fa;
            padding: 10px 20px;
            display: flex;
            gap: 15px;
            align-items: center;
            flex-wrap: wrap;
            border-bottom: 1px solid #dee2e6;
        }}
        .control-group {{
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .control-group label {{
            font-size: 13px;
            color: #495057;
            font-weight: 500;
        }}
        .toggle-btn {{
            padding: 6px 12px;
            border: 1px solid #dee2e6;
            border-radius: 4px;
            background: white;
            cursor: pointer;
            font-size: 13px;
            transition: all 0.2s;
        }}
        .toggle-btn:hover {{
            background: #e9ecef;
        }}
        .toggle-btn.active {{
            background: #667eea;
            color: white;
            border-color: #667eea;
        }}
        #address-list {{
            position: absolute;
            top: 130px;
            right: 10px;
            width: 320px;
            max-height: calc(100vh - 150px);
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 12px rgba(0,0,0,0.15);
            overflow: hidden;
            z-index: 100;
            display: none;
        }}
        #address-list.show {{
            display: block;
        }}
        #address-list-header {{
            background: #667eea;
            color: white;
            padding: 12px 15px;
            font-weight: 600;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        #address-list-header .close {{
            cursor: pointer;
            font-size: 18px;
        }}
        #address-list-content {{
            max-height: calc(100vh - 200px);
            overflow-y: auto;
        }}
        .address-item {{
            padding: 12px 15px;
            border-bottom: 1px solid #eee;
            cursor: pointer;
            transition: background 0.2s;
        }}
        .address-item:hover {{
            background: #f8f9fa;
        }}
        .address-item .addr {{
            font-size: 13px;
            color: #333;
            margin-bottom: 3px;
        }}
        .address-item .building {{
            font-size: 12px;
            color: #667eea;
        }}
        .info-window {{
            padding: 10px;
            min-width: 200px;
        }}
        .info-window .title {{
            font-weight: 600;
            font-size: 14px;
            color: #333;
            margin-bottom: 5px;
        }}
        .info-window .addr {{
            font-size: 13px;
            color: #666;
        }}
        .info-window .links {{
            margin-top: 8px;
            display: flex;
            gap: 8px;
        }}
        .info-window .links a {{
            font-size: 12px;
            color: #667eea;
            text-decoration: none;
        }}
        .info-window .links a:hover {{
            text-decoration: underline;
        }}
        @media (max-width: 768px) {{
            #address-list {{
                width: calc(100% - 20px);
                left: 10px;
            }}
        }}
    </style>
</head>
<body>
    <div id="header">
        <h1>🏠 {title}</h1>
        <div class="info">총 {len(markers)}개 단지</div>
    </div>

    <div id="controls">
        <div class="control-group">
            <label>레이어:</label>
            <button class="toggle-btn" id="btn-transit" onclick="toggleTransit()">🚇 지하철</button>
            <button class="toggle-btn" id="btn-traffic" onclick="toggleTraffic()">🚗 실시간 교통</button>
            <button class="toggle-btn" id="btn-bicycle" onclick="toggleBicycle()">🚴 자전거</button>
        </div>
        <div class="control-group">
            <button class="toggle-btn" id="btn-list" onclick="toggleAddressList()">📋 주소 목록</button>
            <button class="toggle-btn" onclick="fitBounds()">📍 전체 보기</button>
        </div>
    </div>

    <div id="map"></div>

    <div id="address-list">
        <div id="address-list-header">
            <span>📋 주소 목록 ({len(markers)}개)</span>
            <span class="close" onclick="toggleAddressList()">✕</span>
        </div>
        <div id="address-list-content"></div>
    </div>

    <script>
        // 마커 데이터
        const markersData = {markers_json};

        // 지도 초기화
        const map = new naver.maps.Map('map', {{
            center: new naver.maps.LatLng({center_lat}, {center_lng}),
            zoom: 12,
            zoomControl: true,
            zoomControlOptions: {{
                position: naver.maps.Position.TOP_LEFT
            }}
        }});

        // 마커 및 정보창 배열
        const markers = [];
        const infoWindows = [];
        let activeInfoWindow = null;

        // 레이어 상태
        let transitLayer = null;
        let trafficLayer = null;
        let bicycleLayer = null;

        // 마커 생성
        markersData.forEach((data, index) => {{
            const marker = new naver.maps.Marker({{
                position: new naver.maps.LatLng(data.lat, data.lng),
                map: map,
                title: data.address,
                icon: {{
                    content: `<div style="
                        background: #667eea;
                        color: white;
                        padding: 5px 8px;
                        border-radius: 20px;
                        font-size: 12px;
                        font-weight: bold;
                        box-shadow: 0 2px 6px rgba(0,0,0,0.3);
                        white-space: nowrap;
                    ">${{index + 1}}</div>`,
                    anchor: new naver.maps.Point(15, 15)
                }}
            }});

            const infoContent = `
                <div class="info-window">
                    <div class="title">${{data.building || '임대주택'}}</div>
                    <div class="addr">${{data.address}}</div>
                    <div class="links">
                        <a href="https://map.naver.com/v5/search/${{encodeURIComponent('서울 ' + data.address)}}" target="_blank">네이버지도</a>
                        <a href="https://map.kakao.com/?q=${{encodeURIComponent('서울 ' + data.address)}}" target="_blank">카카오맵</a>
                        <a href="https://www.google.com/maps/search/${{encodeURIComponent('서울 ' + data.address)}}" target="_blank">구글맵</a>
                    </div>
                </div>
            `;

            const infoWindow = new naver.maps.InfoWindow({{
                content: infoContent,
                borderWidth: 0,
                backgroundColor: 'white',
                borderRadius: '8px',
                boxShadow: '0 2px 12px rgba(0,0,0,0.15)'
            }});

            naver.maps.Event.addListener(marker, 'click', () => {{
                if (activeInfoWindow) {{
                    activeInfoWindow.close();
                }}
                infoWindow.open(map, marker);
                activeInfoWindow = infoWindow;
            }});

            markers.push(marker);
            infoWindows.push(infoWindow);
        }});

        // 주소 목록 생성
        const listContent = document.getElementById('address-list-content');
        markersData.forEach((data, index) => {{
            const item = document.createElement('div');
            item.className = 'address-item';
            item.innerHTML = `
                <div class="addr">${{index + 1}}. ${{data.address}}</div>
                ${{data.building ? `<div class="building">${{data.building}}</div>` : ''}}
            `;
            item.onclick = () => {{
                map.setCenter(new naver.maps.LatLng(data.lat, data.lng));
                map.setZoom(16);
                if (activeInfoWindow) activeInfoWindow.close();
                infoWindows[index].open(map, markers[index]);
                activeInfoWindow = infoWindows[index];
            }};
            listContent.appendChild(item);
        }});

        // 지하철 레이어 토글
        function toggleTransit() {{
            const btn = document.getElementById('btn-transit');
            if (transitLayer) {{
                transitLayer.setMap(null);
                transitLayer = null;
                btn.classList.remove('active');
            }} else {{
                transitLayer = new naver.maps.TransitLayer();
                transitLayer.setMap(map);
                btn.classList.add('active');
            }}
        }}

        // 실시간 교통 레이어 토글
        function toggleTraffic() {{
            const btn = document.getElementById('btn-traffic');
            if (trafficLayer) {{
                trafficLayer.setMap(null);
                trafficLayer = null;
                btn.classList.remove('active');
            }} else {{
                trafficLayer = new naver.maps.TrafficLayer();
                trafficLayer.setMap(map);
                btn.classList.add('active');
            }}
        }}

        // 자전거 레이어 토글
        function toggleBicycle() {{
            const btn = document.getElementById('btn-bicycle');
            if (bicycleLayer) {{
                bicycleLayer.setMap(null);
                bicycleLayer = null;
                btn.classList.remove('active');
            }} else {{
                bicycleLayer = new naver.maps.BicycleLayer();
                bicycleLayer.setMap(map);
                btn.classList.add('active');
            }}
        }}

        // 주소 목록 토글
        function toggleAddressList() {{
            const list = document.getElementById('address-list');
            const btn = document.getElementById('btn-list');
            list.classList.toggle('show');
            btn.classList.toggle('active');
        }}

        // 모든 마커가 보이도록 지도 범위 조정
        function fitBounds() {{
            if (markers.length === 0) return;

            const bounds = new naver.maps.LatLngBounds();
            markers.forEach(marker => {{
                bounds.extend(marker.getPosition());
            }});
            map.fitBounds(bounds, {{
                top: 50,
                right: 50,
                bottom: 50,
                left: 50
            }});
        }}

        // 지도 클릭 시 정보창 닫기
        naver.maps.Event.addListener(map, 'click', () => {{
            if (activeInfoWindow) {{
                activeInfoWindow.close();
                activeInfoWindow = null;
            }}
        }});

        // 초기에 지하철 레이어 활성화
        setTimeout(() => {{
            toggleTransit();
        }}, 500);
    </script>
</body>
</html>'''

        return html

    def visualize_from_csv(self, csv_path: Path, output_dir: Path = None) -> Optional[Path]:
        """
        CSV 파일에서 주소를 읽어 시각화

        Args:
            csv_path: 도로명주소.csv 파일 경로
            output_dir: HTML 파일 저장 디렉토리 (기본: CSV와 같은 위치)

        Returns:
            생성된 HTML 파일 경로
        """
        import csv as csv_module

        if not csv_path.exists():
            print(f"[오류] CSV 파일을 찾을 수 없습니다: {csv_path}")
            return None

        # CSV에서 주소 읽기
        addresses = []
        with open(csv_path, 'r', encoding='utf-8-sig') as f:
            reader = csv_module.DictReader(f)
            for row in reader:
                if '도로명주소' in row and row['도로명주소']:
                    addresses.append(row['도로명주소'])

        if not addresses:
            print("[오류] CSV 파일에 주소가 없습니다.")
            return None

        print(f"[시각화] {len(addresses)}개 주소 처리 중...")

        # 지오코딩
        geocoded = self.geocode_addresses(addresses)

        if not geocoded:
            print("[오류] 지오코딩된 주소가 없습니다.")
            return None

        # HTML 생성
        title = csv_path.parent.name  # 폴더명 = 공고 제목
        output_dir = output_dir or csv_path.parent
        html_path = output_dir / '지도_시각화.html'

        return self.generate_html(geocoded, title, html_path)

    def visualize_notice(self,
                         title: str,
                         addresses: List[str],
                         output_dir: Path) -> Optional[Path]:
        """
        공고 데이터로 시각화 HTML 생성

        Args:
            title: 공고 제목
            addresses: 도로명 주소 목록
            output_dir: 출력 디렉토리

        Returns:
            생성된 HTML 파일 경로
        """
        if not addresses:
            print("[오류] 시각화할 주소가 없습니다.")
            return None

        print(f"\n[시각화] {title}")
        print(f"  주소 수: {len(addresses)}개")

        # 지오코딩
        geocoded = self.geocode_addresses(addresses)

        if not geocoded:
            print("  [오류] 지오코딩 실패")
            return None

        # HTML 생성
        html_path = output_dir / '지도_시각화.html'
        return self.generate_html(geocoded, title, html_path)


def main():
    """테스트 / 독립 실행"""
    import sys

    visualizer = MapVisualizer()

    # API 키 확인
    print("=" * 50)
    print("네이버 지도 시각화 모듈")
    print("=" * 50)

    if visualizer.kakao_api_key:
        print("[OK] 카카오 API 키 설정됨 (지오코딩 가능)")
    else:
        print("[경고] 카카오 API 키 없음")
        print("       .env 파일에 KAKAO_REST_API_KEY를 설정하세요.")

    if visualizer.naver_client_id:
        print("[OK] 네이버 지도 Client ID 설정됨")
    else:
        print("[경고] 네이버 지도 Client ID 없음")
        print("       .env 파일에 NAVER_MAP_CLIENT_ID를 설정하세요.")
        print("       발급: https://console.ncloud.com → Maps → Web Dynamic Map")

    print()

    # 명령줄 인수로 CSV 파일 경로 받기
    if len(sys.argv) > 1:
        csv_path = Path(sys.argv[1])
        result = visualizer.visualize_from_csv(csv_path)
        if result:
            print(f"\n[완료] HTML 파일 생성: {result}")
            print("       브라우저에서 열어 지도를 확인하세요.")
    else:
        # 기존 데이터 폴더에서 CSV 찾기
        data_dir = project_root / 'data' / 'sh'
        if data_dir.exists():
            csv_files = list(data_dir.glob('*/도로명주소.csv'))
            if csv_files:
                print(f"발견된 CSV 파일: {len(csv_files)}개")
                for csv_file in csv_files:
                    print(f"  - {csv_file.parent.name}")
                print()
                print("사용법: python -m modules.map_visualizer <CSV 파일 경로>")
            else:
                print("data/sh 폴더에 도로명주소.csv 파일이 없습니다.")
        else:
            print("data/sh 폴더가 없습니다. 먼저 main.py를 실행하세요.")


if __name__ == '__main__':
    main()
