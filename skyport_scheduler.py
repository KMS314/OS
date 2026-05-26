import sys
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import platform

# 한글 폰트 깨짐 방지 설정
if platform.system() == 'Windows':
    plt.rcParams['font.family'] = 'Malgun Gothic'
elif platform.system() == 'Darwin': # Mac
    plt.rcParams['font.family'] = 'AppleGothic'
plt.rcParams['axes.unicode_minus'] = False

# ==========================================
# 1. 승객(Passenger) 데이터 모델
# ==========================================
class Passenger:
    def __init__(self, pid, arrival, cls, svc):
        self.pid = pid          
        self.arrival = arrival  
        self.cls = cls          # 1: First, 2: Business, 3: Economy
        self.svc = svc          
        
        self.start_time = -1
        self.comp_time = -1
        self.tat = -1

    def get_class_name(self):
        return {1: "FIRST", 2: "BUSINESS", 3: "ECONOMY"}[self.cls]

    def reset(self):
        """다양한 스케줄러 테스트를 위해 결과값 초기화"""
        self.start_time = -1
        self.comp_time = -1
        self.tat = -1


# ==========================================
# 2. 스케줄러 모듈들 (Strategy Pattern)
# ==========================================

class BaselineA_FCFS:
    """Baseline A: 등급 상관없이 도착 순서(FCFS) -> ID 순 정렬"""
    def schedule(self, current_time, waiting_list, free_counters):
        assignments = []
        # 도착 시간 순, 같으면 ID 순 정렬
        waiting_list.sort(key=lambda x: (x.arrival, x.pid))
        
        for c in free_counters:
            if not waiting_list: break
            selected = waiting_list.pop(0)
            assignments.append((selected, c))
        return assignments

class BaselineB_Priority:
    """Baseline B: 엄격한 등급 우선순위 -> FCFS -> ID 순 정렬"""
    def schedule(self, current_time, waiting_list, free_counters):
        assignments = []
        # 등급(1->2->3) 순, 같으면 도착 순, 같으면 ID 순 정렬
        waiting_list.sort(key=lambda x: (x.cls, x.arrival, x.pid))
        
        for c in free_counters:
            if not waiting_list: break
            selected = waiting_list.pop(0)
            assignments.append((selected, c))
        return assignments

class BaselineC_SJF:
    """Baseline C: 등급 상관없이 서비스 시간 짧은 순(SJF) -> FCFS -> ID 순 정렬"""
    def schedule(self, current_time, waiting_list, free_counters):
        assignments = []
        # 서비스 시간 순, 같으면 도착 순, 같으면 ID 순 정렬
        waiting_list.sort(key=lambda x: (x.svc, x.arrival, x.pid))
        
        for c in free_counters:
            if not waiting_list: break
            selected = waiting_list.pop(0)
            assignments.append((selected, c))
        return assignments

class Proposed_FastTrack:
    """제안 기법: 3 Queues + 4번 카운터 일반석(SJF) 패스트트랙 공용화"""
    def schedule(self, current_time, waiting_list, free_counters):
        assignments = []
        free_counters.sort(key=lambda c: c['id'], reverse=True) # 4번 카운터가 먼저 고르게 함
        
        for c in free_counters:
            if not waiting_list: break
            
            first_q = [p for p in waiting_list if p.cls == 1]
            biz_q   = [p for p in waiting_list if p.cls == 2]
            eco_q   = [p for p in waiting_list if p.cls == 3]
            
            selected = None
            if c['id'] == 4: # 패스트트랙 카운터
                if eco_q:     selected = min(eco_q, key=lambda x: (x.svc, x.arrival, x.pid))
                elif first_q: selected = min(first_q, key=lambda x: (x.arrival, x.pid))
                elif biz_q:   selected = min(biz_q, key=lambda x: (x.arrival, x.pid))
            else: # 일반 카운터
                if first_q:   selected = min(first_q, key=lambda x: (x.arrival, x.pid))
                elif biz_q:   selected = min(biz_q, key=lambda x: (x.arrival, x.pid))
                elif eco_q:   selected = min(eco_q, key=lambda x: (x.svc, x.arrival, x.pid))
                
            if selected:
                waiting_list.remove(selected)
                assignments.append((selected, c))
        return assignments


# ==========================================
# 3. 이산 사건 시뮬레이션 엔진
# ==========================================
class Simulator:
    def __init__(self, data, scheduler):
        self.unprocessed = sorted(data, key=lambda x: x.arrival)
        self.scheduler = scheduler
        self.counters = [{'id': i, 'busy_until': 0} for i in range(5)]
        self.waiting = []
        self.completed = []

    def run(self):
        t = 0 
        while self.unprocessed or self.waiting or any(c['busy_until'] > t for c in self.counters):
            while self.unprocessed and self.unprocessed[0].arrival <= t:
                self.waiting.append(self.unprocessed.pop(0))
                
            free_counters = [c for c in self.counters if c['busy_until'] <= t]
            
            if not free_counters and not self.waiting:
                next_times = [c['busy_until'] for c in self.counters if c['busy_until'] > t]
                if self.unprocessed: next_times.append(self.unprocessed[0].arrival)
                t = min(next_times)
                continue
                
            if free_counters and self.waiting:
                assignments = self.scheduler.schedule(t, self.waiting, free_counters)
                
                for passenger, counter in assignments:
                    passenger.start_time = max(t, counter['busy_until'])
                    passenger.comp_time = passenger.start_time + passenger.svc
                    passenger.tat = passenger.comp_time - passenger.arrival
                    
                    counter['busy_until'] = passenger.comp_time
                    self.completed.append(passenger)
                    
            next_times = [c['busy_until'] for c in self.counters if c['busy_until'] > t]
            if self.unprocessed: next_times.append(self.unprocessed[0].arrival)
            if next_times: t = max(t, min(next_times))
            else: break


# ==========================================
# 4. Gantt 차트 시각화 함수
# ==========================================
def draw_gantt_chart(completed_data, title_name):
    completed_data.sort(key=lambda x: x.pid)
    fig, ax = plt.subplots(figsize=(14, 12))
    
    color_map = {1: "#ff9999", 2: "#66b3ff", 3: "#99ff99"}

    for i, p in enumerate(completed_data):
        color = color_map[p.cls]
        
        # 1. 대기 시간 구역 (hatch 패턴 적용)
        wait_time = p.start_time - p.arrival
        if wait_time > 0:
            ax.barh(i, wait_time, left=p.arrival, height=0.6, color='#e0e0e0', edgecolor='black', hatch='//', zorder=2)
        
        # 2. 서비스 시간 구역
        ax.barh(i, p.svc, left=p.start_time, height=0.6, color=color, edgecolor='black', zorder=3)
        
        # 3. 요구 시간 기준점 기호 (v, ^, |) 표시
        ax.text(p.arrival, i, 'v', color='blue', va='center', ha='center', fontsize=9, fontweight='bold', zorder=4)
        ax.text(p.start_time, i, '^', color='black', va='center', ha='center', fontsize=9, fontweight='bold', zorder=4)
        ax.text(p.comp_time, i, '|', color='red', va='center', ha='center', fontsize=10, fontweight='bold', zorder=4)
        
        # 4. 행 우측 끝에 개별 TAT 출력
        ax.text(p.comp_time + 0.8, i, f"TAT: {p.tat}", va='center', ha='left', fontsize=8, color='black')

    # 레이아웃 및 틱 설정
    ax.set_ylim(-1, len(completed_data))
    ax.set_xlim(0, max(p.comp_time for p in completed_data) + 12)
    ax.set_xlabel('시간 흐름 (Time Unit)', fontsize=12)
    ax.set_ylabel('승객 ID (Passenger ID)', fontsize=12)
    
    ax.set_yticks(range(len(completed_data)))
    ax.set_yticklabels([f"P{p.pid:02d}" for p in completed_data], fontsize=8)
    ax.invert_yaxis() # 위에서부터 P01 정렬
    ax.grid(True, axis='x', linestyle='--', alpha=0.5, zorder=1)

    # 평가 지표 산출
    tot_tat = sum(p.tat for p in completed_data)
    att = tot_tat / len(completed_data)
    att_c1 = sum(p.tat for p in completed_data if p.cls == 1) / sum(1 for p in completed_data if p.cls == 1)
    att_c2 = sum(p.tat for p in completed_data if p.cls == 2) / sum(1 for p in completed_data if p.cls == 2)
    att_c3 = sum(p.tat for p in completed_data if p.cls == 3) / sum(1 for p in completed_data if p.cls == 3)

    # 우측 상단 범례 명세서 규격 매핑
    legend_patches = [
        mpatches.Patch(color='#ff9999', label=f'1등석 (First) 서비스 [ATT: {att_c1:.2f}]'),
        mpatches.Patch(color='#66b3ff', label=f'비즈니스 (Business) 서비스 [ATT: {att_c2:.2f}]'),
        mpatches.Patch(color='#99ff99', label=f'일반석 (Economy) 서비스 [ATT: {att_c3:.2f}]'),
        mpatches.Patch(facecolor='#e0e0e0', hatch='//', edgecolor='black', label='대기 시간 (Wait Time)'),
        mpatches.Patch(color='white', label=f'■ 시스템 전체 ATT: {att:.2f}'),
        mpatches.Patch(color='white', label='v : arrival_time (도착 시간 기점)'),
        mpatches.Patch(color='white', label='^ : service_start_time (시작 시간 기점)'),
        mpatches.Patch(color='white', label='| : completion_time (완료 시간 기점)'),
        mpatches.Patch(color='white', label='※ 전체 막대 길이 = turnaround_time (반환 시간)')
    ]
    
    ax.legend(handles=legend_patches, loc='upper right', fontsize=10, shadow=True, facecolor='#fdfdfd')
    ax.set_title(f'스케줄링 분석 - {title_name}', fontsize=15, fontweight='bold', pad=15)
    plt.tight_layout()
    plt.show()


# ==========================================
# 5. 메인 실행부
# ==========================================
if __name__ == "__main__":
    # 1. 파일 데이터 백업 파싱
    raw_passengers = []
    try:
        with open('input.txt', 'r', encoding='utf-8') as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) >= 4 and parts[0].isdigit():
                    raw_passengers.append((int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3])))
    except FileNotFoundError:
        print("에러: 'input.txt' 파일이 필요합니다.")
        sys.exit(1)

    # 테스트할 네 가지 스케줄러 정의
    test_cases = [
        ("Baseline A (FCFS 단순 선입선출)", BaselineA_FCFS()),
        ("Baseline B (Strict Priority 엄격한 등급 우선)", BaselineB_Priority()),
        ("Baseline C (Non-preemptive SJF 최소 작업 우선)", BaselineC_SJF()),
        ("Proposed Strategy (3 Queues + 일반석 패스트트랙 1개)", Proposed_FastTrack())
    ]

    for title, scheduler_instance in test_cases:
        # 매 회차마다 객체를 새로 독립 생성하여 의존성 분리
        passengers_list = [Passenger(pid, arr, cls, svc) for pid, arr, cls, svc in raw_passengers]
        
        print(f"▶ {title} 시뮬레이션 가동 중...")
        sim = Simulator(passengers_list, scheduler_instance)
        sim.run()

        print("\n===== 승객별 시뮬레이션 결과 =====")
        print(f"{'ID':<5}{'CLS':<6}{'ARR':<6}{'SVC':<6}{'START':<8}{'COMP':<8}{'TAT':<6}")

        for p in sorted(sim.completed, key=lambda x: x.pid):
            print(f"{p.pid:<5}{p.cls:<6}{p.arrival:<6}{p.svc:<6}{p.start_time:<8}{p.comp_time:<8}{p.tat:<6}")
        
        # 각 결과 화면 표출 (창을 닫으면 다음 스케줄러 그래프가 팝업됩니다)
        draw_gantt_chart(sim.completed, title)
        
    print("✅ 모든 베이스라인 및 제안 기법 시뮬레이션 그래프 출력 완료!")
