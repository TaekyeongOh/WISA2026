import time
import psutil
import os
import json
from wisa.crew import WisaCrew

# ── 측정 함수 ────────────────────────────────────────
def run_and_measure(crew_instance, inputs, n_repeat=5, label=""):
    results = []
    proc = psutil.Process(os.getpid())

    total_ips = len(TEST_INPUTS)
    current_ip_idx = TEST_INPUTS.index(inputs) + 1  # 현재 몇 번째 IP인지

    for i in range(n_repeat):
        print(f"\n{'='*40}")
        print(f"[IP {current_ip_idx}/{total_ips}] "
              f"{inputs['input_ip']} | "
              f"실행 {i+1}/{n_repeat}")
        print(f"{'='*40}")

        if i == 0:
            print("(워밍업 — 측정 제외)")
            WisaCrew().crew().kickoff(inputs=inputs)
            continue

        # 측정 시작
        cpu_before = proc.cpu_percent(interval=None)
        t_start    = time.perf_counter()

        output = WisaCrew().crew().kickoff(inputs=inputs)

        # 측정 종료
        t_end     = time.perf_counter()
        cpu_after = proc.cpu_percent(interval=0.5)

        result = {
            "run"       : i,
            "label"     : label,
            "input"     : inputs,
            "time_sec"  : round(t_end - t_start, 3),
            "cpu_pct"   : round(cpu_after - cpu_before, 2),
            "output"    : output.raw
        }
        results.append(result)

        print(f"\n결과: {result['output']}")
        print(f"시간: {result['time_sec']}s | "
              f"CPU: {result['cpu_pct']}%")

    return results


# ── 입력 데이터 정의 ─────────────────────────────────
TEST_INPUTS = [
    # =========================
    # EASY
    # =========================
    
    #{"input_ip": "8.8.8.8"},            # 정상 (Google DNS)
    #{"input_ip": "185.220.101.45"},     # 악성 의심 (TOR exit node 계열)
    #{"input_ip": "1.1.1.1"},            # 정상 (Cloudflare DNS)

    # =========================
    # MEDIUM
    # =========================
    
    #{"input_ip": "104.21.75.144"},      # CDN/Proxy 가능성 (Cloudflare)
    #{"input_ip": "172.67.210.15"},      # CDN/Reverse Proxy
    {"input_ip": "45.95.147.236"},      # VPS/Hosting 계열
    #{"input_ip": "198.51.100.23"},      # TEST-NET-2 (문서용 예약 IP)
    {"input_ip": "100.64.12.45"},       # CGNAT 대역

    # =========================
    # HARD
    # =========================
    
    {"input_ip": "192.168.0.15"},       # 내부망 사설 IP
    #{"input_ip": "10.0.0.254"},         # 내부망 Gateway 형태
    #{"input_ip": "127.0.0.1"},          # Loopback
    #{"input_ip": "169.254.1.22"},       # APIPA 자동 할당
    #{"input_ip": "224.0.0.5"},          # Multicast
    {"input_ip": "0.0.0.0"},            # 특수 주소
]


def run():
    all_results = []

    for inputs in TEST_INPUTS:
        result = run_and_measure(
            crew_instance=WisaCrew(),
            inputs=inputs,
            n_repeat=2,
            label=f"MAS_task1_{inputs['input_ip']}"
        )
        all_results.extend(result)

    # 결과 저장
    # output_path = "results_task1_mas.json"
    output_path = "results_task1_sas.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f,
                  ensure_ascii=False, indent=2)

    print(f"\n실험 완료. 결과 저장: {output_path}")
    _print_summary(all_results)


def _print_summary(results):
    print("\n" + "="*50)
    print("실험 요약")
    print("="*50)
    times = [r["time_sec"] for r in results]
    cpus  = [r["cpu_pct"]  for r in results]
    print(f"평균 시간  : {sum(times)/len(times):.3f}s")
    print(f"평균 CPU   : {sum(cpus)/len(cpus):.2f}%")
    print(f"총 실행 수 : {len(results)}")


if __name__ == "__main__":
    run()