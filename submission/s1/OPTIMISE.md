# S1 — Phân tích tối ưu pipeline GPU

## Baseline và phương pháp

Các lượt dùng RTX 4060 Ti trên Windows ([môi trường](../../results/env.json)). Baseline được đo và profile trước khi sửa. Trung vị một bước train mất 3,24 ms chờ dữ liệu và 10,57 ms cho chuyển dữ liệu cùng tính toán ([profile](../../results/s1/profile_baseline_summary.json)). Profile không tách riêng thời gian truyền khỏi tính toán. Baseline đạt 1.286 ảnh/giây khi train, 3.817 ảnh/giây khi inference ([raw](../../results/s1/bench_baseline.json)).

Mỗi lượt thay một yếu tố so với phiên bản trước; lịch sử commit và [raw benchmark](../../results/s1/) giữ bằng chứng. Throughput là ảnh/giây, p95 là mili giây mỗi batch. Các lượt chạy trên PC đang hoạt động nên có thể bị ảnh hưởng bởi tải khác.

| Tag | Thay đổi so với lượt trước | Train ảnh/s | Inference ảnh/s | p95 ms/batch | Agreement |
|---|---|---:|---:|---:|---:|
| baseline | Chưa tối ưu | 1.286 | 3.817 | 2,25 | 100% |
| infer_batch64 | Batch inference 16 → 64 | 938 | 4.426 | 4,39 | 100% |
| train_amp | Autocast và GradScaler khi train | 711 | 3.918 | 6,23 | 100% |
| train_batch64 | Batch train 16 → 64 | 1.577 | 2.798 | 7,48 | 100% |
| infer_batch256 | Batch inference 64 → 256 | 1.575 | 2.481 | 21,79 | 100% |
| infer_amp | Autocast inference | 1.081 | 2.382 | 24,15 | 99,95% |
| infer64_amp | Batch inference 256 → 64 | 1.538 | 3.029 | 5,19 | 99,95% |
| infer_cache | Cache ảnh test sau resize và normalize | 1.446 | 9.942 | 5,08 | 99,95% |

Agreement so dự đoán với tham chiếu FP32 trên cùng trọng số; các lượt trong bảng đều đạt ngưỡng 98%.

## Nhận xét từng thay đổi

- **Tăng batch inference:** batch 16 có nhiều lần gọi model nhỏ. Tăng lên 64 cải thiện throughput từ 3.817 lên 4.426 ảnh/giây trong hai lượt tương ứng, nhưng p95 mỗi batch tăng từ 2,25 lên 4,39 ms. Đây là latency của batch, không trực tiếp là latency end-to-end của từng request.
- **AMP train:** giả thuyết là FP16 tận dụng GPU tốt hơn. Trong lượt `train_amp`, throughput train giảm từ 938 xuống 711 ảnh/giây so với lượt trước. Một lần đo không đủ xác định nguyên nhân chính xác; đây là thay đổi không giúp trong điều kiện đo này. Tăng batch train lên 64 ở lượt tiếp theo đạt 1.577 ảnh/giây; loss trung bình phần cuối là 1,671 so với baseline 1,823. Thay batch cũng thay đổi số bước và động lực huấn luyện.
- **Batch inference 256 và AMP inference:** tăng batch 64 lên 256 làm inference giảm từ 2.798 xuống 2.481 ảnh/giây và tăng p95 từ 7,48 lên 21,79 ms/batch giữa hai lượt tương ứng. Bật AMP inference ở batch 256 đạt 2.382 ảnh/giây, thấp hơn lượt trước; giảm về batch 64 sau đó đạt 3.029 ảnh/giây. Các số không chứng minh AMP luôn chậm: overhead và tải máy có thể thay đổi.
- **Cache tiền xử lý:** việc lặp lại resize và normalize khi đọc ảnh test có thể làm CPU thành nút thắt. Lưu sẵn tensor test trước vòng inference đưa throughput từ 3.029 lên 9.942 ảnh/giây, với agreement 99,95%. Tuy nhiên, cache áp dụng cho tập ảnh test cố định; nó không thể hiện tốc độ xử lý ảnh mới của dịch vụ. Benchmark tạo loader trước khi bắt đầu đồng hồ cold start và throughput, nên số liệu không gồm chi phí tạo cache. Một phép đo riêng tạo loader mất 0,743 giây và cache chiếm 98.304.000 byte ([log](../../logs/s1-loader-timing.txt)); đây là một lần đo, không phải p95.

Chọn `infer_cache` để export vì throughput đo được cao nhất và đạt guard ([s1.json](../../results/s1.json)). Cold start benchmark báo 0,165 giây nhưng không gồm tạo cache; không dùng con số đó như cold start đầy đủ của dịch vụ mới hoặc của Whisper. Cần đo lại end-to-end trên dữ liệu đến thực tế trước khi sizing dịch vụ.
