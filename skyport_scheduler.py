import sys
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import platform

# 한글 폰트 깨짐 방지 설정
if platform.system() == 'Windows':
    plt.rcParams['font.family'] = 'Malgun Gothic'
elif platform.system() == 'Darwin':
    plt.rcParams['font.family'] = 'AppleGothic'
plt.rcParams['axes.unicode_minus'] = False

# ==========================================
# 1. 승객(Passenger) 데이터 모델 (NTAT 추가)
# ==========================================
class Passenger:
    def __init__(self, pid, arrival, cls, svc):
        self.pid = pid          
        self.arrival = arrival  
        self.cls = cls          
        self.svc = svc          
        
        self.start_time = -1
        self.comp_time = -1
        self.tat = -1
        self.ntat = -1.0 # 정규화된 TAT (Normalized TAT)

    def get_class_name(self):
        return {1: "FIRST", 2: "BUSINESS", 3: "ECONOMY"}[self.cls]


# ==========================================
# 2. 지정 조건 스케줄러 (C1=First, C2=Biz, C3=Eco, C4/C5=Flex)
# ==========================================
class AssignedCounterScheduler:
    def schedule(self, current_time, waiting_list, free_counters):
        assignments = []
        free_counters.sort(key=lambda c: c['id'])
        
        for c in free_counters:
            if not waiting_list: break
            
            first_q = [p for p in waiting_list if p.cls == 1]
            biz_q   = [p for p in waiting_list if p.cls == 2]
            eco_q   = [p for p in waiting_list if p.cls == 3]
            
            selected = None
            
            if c['id'] == 0:    # C1: 1등석 전담
                if first_q:    selected = min(first_q, key=lambda x: (x.arrival, x.pid))
                elif biz_q:    selected = min(biz_q, key=lambda x: (x.arrival, x.pid))
                elif eco_q:    selected = min(eco_q, key=lambda x: (x.svc, x.arrival, x.pid))
            elif c['id'] == 1:  # C2: 비즈니스석 전담
                if biz_q:      selected = min(biz_q, key=lambda x: (x.arrival, x.pid))
                elif first_q:  selected = min(first_q, key=lambda x: (x.arrival, x.pid))
                elif eco_q:    selected = min(eco_q, key=lambda x: (x.svc, x.arrival, x.pid))
            elif c['id'] == 2:  # C3: 일반석 전담 (SJF)
                if eco_q:      selected = min(eco_q, key=lambda x: (x.svc, x.arrival, x.pid))
                elif first_q:  selected = min(first_q, key=lambda x: (x.arrival, x.pid))
                elif biz_q:    selected = min(biz_q, key=lambda x: (x.arrival, x.pid))
            else:               # C4, C5: Flex (일반석 최우선 지원)
                if eco_q:      selected = min(eco_q, key=lambda x: (x.svc, x.arrival, x.pid))
                elif first_q:  selected = min(first_q, key=lambda x: (x.arrival, x.pid))
                elif biz_q:    selected = min(biz_q, key=lambda x: (x.arrival, x.pid))
                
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
        self.counters = [{'id': i, 'busy_until': 0, 'processed_count': 0, 'total_work_time': 0} for i in range(5)]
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
                    
                    # ★ 정규화된 TAT (NTAT) 계산 (TAT / 서비스 시간)
                    passenger.ntat = passenger.tat / passenger.svc
                    
                    counter['busy_until'] = passenger.comp_time
                    counter['processed_count'] += 1
                    counter['total_work_time'] += passenger.svc
                    
                    self.completed.append(passenger)
                    
            next_times = [c['busy_until'] for c in self.counters if c['busy_until'] > t]
            if self.unprocessed: next_times.append(self.unprocessed[0].arrival)
            if next_times: t = max(t, min(next_times))
            else: break

    def print_text_results(self):
        self.completed.sort(key=lambda x: x.pid)
        print("="*75)
        # NTAT 계산을 명확히 보여주기 위해 Svc(서비스 시간) 항목도 표에 추가했습니다.
        print(f"{'ID':<4} | {'Class':<9} | {'Arr':<3} | {'Svc':<3} | {'Start':<5} | {'Comp':<4} | {'TAT':<4} | {'NTAT (정규화)'}")
        print("="*75)
        for p in self.completed:
            print(f"P{p.pid:02d} | {p.get_class_name():<9} | {p.arrival:<3} | {p.svc:<3} | {p.start_time:<5} | {p.comp_time:<4} | {p.tat:<4} | {p.ntat:.2f}")
        print("="*75)
        
        # 1. 평균 반환 시간 (ATT) 계산
        tot_tat = sum(p.tat for p in self.completed)
        att = tot_tat / len(self.completed)
        att_c1 = sum(p.tat for p in self.completed if p.cls == 1) / sum(1 for p in self.completed if p.cls == 1)
        att_c2 = sum(p.tat for p in self.completed if p.cls == 2) / sum(1 for p in self.completed if p.cls == 2)
        att_c3 = sum(p.tat for p in self.completed if p.cls == 3) / sum(1 for p in self.completed if p.cls == 3)
        
        # 2. ★ 평균 정규화 반환 시간 (Normalized ATT) 계산
        tot_ntat = sum(p.ntat for p in self.completed)
        natt = tot_ntat / len(self.completed)
        natt_c1 = sum(p.ntat for p in self.completed if p.cls == 1) / sum(1 for p in self.completed if p.cls == 1)
        natt_c2 = sum(p.ntat for p in self.completed if p.cls == 2) / sum(1 for p in self.completed if p.cls == 2)
        natt_c3 = sum(p.ntat for p in self.completed if p.cls == 3) / sum(1 for p in self.completed if p.cls == 3)

        print("\n[ 📈 최종 성능 평가 지표 (ATT 및 정규화된 ATT) ]")
        print(f"전체 평균 반환 시간     (ATT): {att:.2f}")
        print(f"전체 정규화된 반환 시간 (NATT): {natt:.2f}")
        print("-" * 40)
        print(f"- FIRST    | ATT: {att_c1:.2f} | NATT: {natt_c1:.2f}")
        print(f"- BUSINESS | ATT: {att_c2:.2f} | NATT: {natt_c2:.2f}")
        print(f"- ECONOMY  | ATT: {att_c3:.2f} | NATT: {natt_c3:.2f}")

        # 3. 카운터별 자원 이용률 통계
        max_comp_time = max(p.comp_time for p in self.completed)
        
        print("\n[ 📊 지정 조건(C1~C5) 기반 카운터별 자원 이용률 분석 ]")
        print("="*65)
        print(f"{'카운터 명칭':<14} | {'처리 승객 수':<10} | {'총 처리 시간':<12} | {'유휴 시간':<10}")
        print("="*65)
        
        for c in sorted(self.counters, key=lambda x: x['id']):
            if c['id'] == 0:   c_name = "C1 (First)"
            elif c['id'] == 1: c_name = "C2 (Business)"
            elif c['id'] == 2: c_name = "C3 (Economy)"
            elif c['id'] == 3: c_name = "C4 (Flex)"
            elif c['id'] == 4: c_name = "C5 (Flex)"
            
            processed = c['processed_count']
            work_time = c['total_work_time']
            idle_time = max_comp_time - work_time
            
            print(f"{c_name:<14} | {processed:<15} | {work_time:<16} | {idle_time:<10}")
        print("="*65)
        print(f"※ 시스템 전체 가동 시간 (Total Makespan): {max_comp_time} Time Units\n")


# ==========================================
# 4. Gantt 차트 시각화 (전체 ATT, NATT 표기 추가)
# ==========================================
def draw_gantt_chart(completed_data):
    completed_data.sort(key=lambda x: x.pid)
    fig, ax = plt.subplots(figsize=(10, 8))
    color_map = {1: "#ff9999", 2: "#66b3ff", 3: "#99ff99"}

    for i, p in enumerate(completed_data):
        color = color_map[p.cls]
        wait_time = p.start_time - p.arrival
        
        if wait_time > 0:
            ax.barh(i, wait_time, left=p.arrival, height=0.6, color='#e0e0e0', edgecolor='black', hatch='//', zorder=2)
        ax.barh(i, p.svc, left=p.start_time, height=0.6, color=color, edgecolor='black', zorder=3)
        
        ax.text(p.arrival, i, 'v', color='blue', va='center', ha='center', fontsize=9, fontweight='bold', zorder=4)
        ax.text(p.start_time, i, '^', color='black', va='center', ha='center', fontsize=9, fontweight='bold', zorder=4)
        ax.text(p.comp_time, i, '|', color='red', va='center', ha='center', fontsize=10, fontweight='bold', zorder=4)
        
        # 개별 승객의 TAT 및 NTAT 표기
        ax.text(p.comp_time + 0.8, i, f"TAT: {p.tat} (NTAT: {p.ntat:.2f})", va='center', ha='left', fontsize=8, color='black')

    ax.set_ylim(-1, len(completed_data))
    ax.set_xlim(0, max(p.comp_time for p in completed_data) + 15)
    ax.set_xlabel('시간 흐름 (Time Unit)', fontsize=12)
    ax.set_ylabel('승객 ID (Passenger ID)', fontsize=12)
    ax.set_yticks(range(len(completed_data)))
    ax.set_yticklabels([f"P{p.pid:02d}" for p in completed_data], fontsize=8)
    ax.invert_yaxis()
    ax.grid(True, axis='x', linestyle='--', alpha=0.5, zorder=1)

    # ★★★ 전체 성능 지표(ATT, NATT) 계산 ★★★
    tot_tat = sum(p.tat for p in completed_data)
    att = tot_tat / len(completed_data)
    tot_ntat = sum(p.ntat for p in completed_data)
    natt = tot_ntat / len(completed_data)

    legend_patches = [
        mpatches.Patch(color='#ff9999', label='1등석 (First) 서비스 구역'),
        mpatches.Patch(color='#66b3ff', label='비즈니스 (Business) 서비스 구역'),
        mpatches.Patch(color='#99ff99', label='일반석 (Economy) 서비스 구역'),
        mpatches.Patch(facecolor='#e0e0e0', hatch='//', edgecolor='black', label='대기 시간 (Wait Time)'),
        # ★★★ 차트 범례에 전체 통계 요약 추가 ★★★
        mpatches.Patch(color='white', label=f'■ 전체 평균 반환 시간 (ATT) : {att:.2f}'),
        mpatches.Patch(color='white', label=f'■ 전체 평균 정규화 반환 시간 (NATT) : {natt:.2f}'),
        mpatches.Patch(color='white', label='----------------------------------------'),
        mpatches.Patch(color='white', label='v : arrival_time (도착 기점)'),
        mpatches.Patch(color='white', label='^ : service_start_time (시작 기점)'),
        mpatches.Patch(color='white', label='| : completion_time (완료 기점)')
    ]
    
    # 범례 상자 크기 및 위치 조정
    ax.legend(handles=legend_patches, loc='upper right', fontsize=10, shadow=True, facecolor='#fdfdfd')
    ax.set_title('지정 카운터 (C1~C5) 및 전체 NTAT 분석 결과', fontsize=15, fontweight='bold', pad=15)
    plt.tight_layout()
    plt.show()

# ==========================================
# 5. 메인 실행부
# ==========================================
if __name__ == "__main__":
    passengers_data = []
    try:
        with open('input.txt', 'r', encoding='utf-8') as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) >= 4 and parts[0].isdigit():
                    passengers_data.append(Passenger(int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3])))
    except FileNotFoundError:
        print("에러: 'input.txt' 파일이 필요합니다.")
        sys.exit(1)

    print("▶ 시뮬레이션 가동 중...")
    sim = Simulator(passengers_data, AssignedCounterScheduler())
    sim.run()
    
    # 터미널에 승객별 상세 지표, 등급별 NATT, 카운터별 통계 출력
    sim.print_text_results()
    
    # 팝업으로 Gantt 차트 출력
    draw_gantt_chart(sim.completed)
