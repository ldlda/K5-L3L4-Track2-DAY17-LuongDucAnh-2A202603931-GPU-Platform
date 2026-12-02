# S2 — Dự đoán, đo song song và autoscale

## Dự đoán so với matrix

[Dự đoán](predictions.yaml) được lưu ở commit `acf7db8` trước khi chạy matrix, với 4 worker. Bảng là tốc độ tương đối so với chạy tuần tự; kết quả đo lấy từ [matrix.json](../../results/s2/matrix.json). Dự đoán được giữ nguyên sau khi đo.

| Workload | Threads dự đoán / đo | Processes dự đoán / đo | Async dự đoán / đo |
|---|---:|---:|---:|
| W1: vòng tính Python | 1,00 / 0,99 | 4,00 / 3,61 | 1,00 / 1,05 |
| W2: SHA-256 | 2,00 / 3,67 | 2,00 / 3,19 | 1,00 / 1,00 |
| W3: gọi server có độ trễ | 4,00 / 3,96 | 4,00 / 3,91 | 4,00 / 3,92 |

W1 chủ yếu chạy Python và bị GIL giới hạn khi dùng threads; process dùng nhiều core nhưng có overhead. CPU work trong coroutine của harness không nhường quyền chạy, nên async gần 1×. W2 gọi SHA-256 trong thư viện C có thể nhả GIL: threads và processes đo được cao hơn dự đoán 2×, cho thấy giả định về giới hạn bộ nhớ và overhead quá thận trọng trong lượt này. W3 chờ IO nên các phương pháp có thể chồng thời gian chờ; cả ba gần dự đoán 4×. Đây là một lượt đo trên VPS Linux bốn CPU logic, không phải cam kết tốc độ cho máy khác.

Process pool ban đầu lỗi do lambda cục bộ không pickle được dưới `spawn`; helper được chuyển ra cấp module. Async dùng semaphore giới hạn coroutine đồng thời, và `gather` giữ thứ tự kết quả. Demo spawn chỉ tạo pool trong nhánh `__main__`.

## Scaling và Amdahl

[Scaling W1](../../results/s2/scale_w1_processes.json) đo 2,963; 1,426; 0,824; 0,803 giây tương ứng 1, 2, 4, 8 process. Lấy một process làm mốc, speedup khoảng 1,00×, 2,08×, 3,60× và 3,69×. Từ 4 lên 8 process gần như không tăng tốc trên máy bốn CPU logic.

Fit bình phương sai số trên speedup theo `S(n) = 1 / (s + (1 − s)/n)` với `0 ≤ s ≤ 1`, dùng cả bốn điểm, cho **s ≈ 0,140**. Đây là tham số hiệu dụng cho lượt đo, không phải phần trăm mã tuần tự được đo trực tiếp: điểm 2 process hơi vượt 2× và điểm 8 process bị giới hạn bởi số CPU, nên mô hình Amdahl đơn giản khớp không hoàn hảo.

## Shard và autoscale

[Shard](../../results/s2/shard.json) xử lý đủ 6.000 kiện đúng một lần, không mất hoặc trùng, imbalance 1,031×. Khóa chia dùng toàn bộ mã kiện để tránh dồn cả kho lớn vào một worker; BLAKE2b tạo hash ổn định giữa process, không phụ thuộc hash ngẫu nhiên của Python.

Hai policy được replay trên cùng trace seed 1318, với `cold_s = 0,1653` giây lấy từ S1 ([CPU](../../results/s2/autoscale_cpu_sim.json), [queue](../../results/s2/autoscale_queue_sim.json)).

| Policy | p95 wait | Worker-giây | Late task-giây | Chi phí mô phỏng |
|---|---:|---:|---:|---:|
| CPU | 217 giây | 303 | 257.725 | 51.848 |
| Queue | 1 giây | 560 | 0 | 560 |

Chi phí mô phỏng là worker-giây cộng `0,2 × late task-giây`; không phải hóa đơn USD. Worker IO-bound dùng ít CPU ngay cả khi hàng đợi tăng, nên policy CPU không phản ứng trong trace này. Policy hàng đợi ước lượng tốc độ việc đến và backlog, tính worker đang khởi động trong số hiện tại và giữ khuyến nghị gần đây để tránh giảm quá nhanh. Nó tốn thêm worker-giây nhưng giảm thời gian chờ và chi phí mô phỏng cho trace này. S1 cold start không tính thời gian tạo cache, vì vậy mô phỏng không đại diện đầy đủ cho cold start dịch vụ thực.

[S2 export](../../results/s2.json) tổng hợp matrix, scaling, shard và hai policy. Kết quả trên seed công khai không đảm bảo hiệu năng trên mọi trace hoặc môi trường live.
