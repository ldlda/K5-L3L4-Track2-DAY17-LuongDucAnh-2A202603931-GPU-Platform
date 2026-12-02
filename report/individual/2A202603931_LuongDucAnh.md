# Báo cáo cá nhân · Lab 17

## 1. Thông tin học viên

- Họ và tên: Luong Duc Anh
- MSSV: 2A202603931
- Lớp: K5L3-T2
- Email: lda@ldlda.com
- Repo: https://github.com/ldlda/Fork-K5-L3L4-Track2-DAY17-LuongDucAnh-2A202603931-GPU-Platform
- Ngày học Day17 theo lịch lớp: 01/12/2026
- S1: GPU NVIDIA RTX 4060 Ti trên PC Windows; S2: VPS Linux bốn CPU logic. Kết quả S1 là phép đo GPU thật, không dùng fixture làm kết quả nộp.

## 2. Tóm tắt

S1 đo baseline, profile và các lượt thay đổi pipeline ResNet-18; lượt chọn cache ảnh inference test. S2 dự đoán trước khi đo, chạy matrix, sửa process/async, shard và so sánh autoscaler. S3 thiết kế dịch vụ transcription cho tổng đài, có hàng đợi ưu tiên và dự báo tải. Thiết kế S3 và manifest là mô tả, chưa triển khai thành ứng dụng.

## 3. Kết quả và bằng chứng

### S1 — GPU

- [Stack GPU](../../submission/s1/STACK.md), [phân tích tối ưu](../../submission/s1/OPTIMISE.md), [môi trường](../../results/env.json).
- [Baseline](../../results/s1/bench_baseline.json), [profile](../../results/s1/profile_baseline_summary.json), [các lần benchmark](../../results/s1/) và [export](../../results/s1.json).
- Lượt chọn `infer_cache` đạt 9.941,59 ảnh/giây và agreement 99,95%. Baseline đạt 3.816,86 ảnh/giây. Cache được tạo trước phần tính thời gian trong benchmark; [phép đo riêng](../../logs/s1-loader-timing.txt) cho thấy một lần tạo loader mất 0,743 giây. Số đo không đại diện tốc độ xử lý ảnh mới liên tục.

### S2 — Cụm worker

- [Dự đoán](../../submission/s2/predictions.yaml) được commit tại `acf7db8` trước matrix; [phân tích](../../submission/s2/FINDINGS.md) và [export](../../results/s2.json).
- [Matrix](../../results/s2/matrix.json), [scaling](../../results/s2/scale_w1_processes.json), [shard](../../results/s2/shard.json), [CPU policy](../../results/s2/autoscale_cpu_sim.json), [queue policy](../../results/s2/autoscale_queue_sim.json) và [log spawn](../../logs/s2-spawn.txt).
- Matrix chạy đủ 12 ô; shard không mất hoặc trùng kiện. Policy queue có p95 1 giây so với 217 giây của policy CPU trong một mô phỏng cụ thể.

### S3 — Thiết kế scale

- [Thiết kế](../../submission/s3/DESIGN.md), [số liệu](../../submission/s3/design.yaml), và manifest [worker](../../submission/s3/manifests/worker-deployments.yaml), [scale](../../submission/s3/manifests/queue-scaling.yaml), [quota](../../submission/s3/manifests/gpu-quota.yaml).
- Ứng dụng lưu audio hai kênh và xử lý sau cuộc gọi, ưu tiên job khẩn. Throughput Whisper là ước lượng từ benchmark bên ngoài, không phải phép đo S1. Image worker và các dịch vụ phụ trong manifest chưa được triển khai.

## 4. Quyết định kỹ thuật và giới hạn

Chọn cache inference trong S1 giúp benchmark trên bộ ảnh test cố định nhanh hơn nhưng đẩy chi phí tiền xử lý ra ngoài khoảng thời gian được benchmark tính. Không suy ra tốc độ đó áp dụng cho ảnh mới trong production. S2 chọn tín hiệu hàng đợi vì CPU thấp có thể đồng thời với backlog lớn cho công việc IO; kết quả so sánh là mô phỏng với cold start từ S1, vốn cũng không gồm tạo cache.

S3 giả định 500 cuộc gọi đồng thời, thời lượng trung bình 5 phút, 2 kênh và 70% mục tiêu sử dụng; với benchmark Whisper ngoài và các giả định đó, kết quả là khoảng 116 worker GPU. Con số này không đảm bảo SLO hoặc hiệu năng Whisper trên L4 và cần được kiểm chứng trên audio thực tế.

## 5. Khó khăn và cách xử lý

Lượt chạy baseline đầu tiên báo thiếu `data/cifar10k.npz` vì dữ liệu còn đang tải; sau khi chuẩn bị dữ liệu hoàn tất, baseline và profile được chạy lại. Process pool ban đầu lỗi pickle lambda cục bộ dưới `spawn`; chuyển helper ra cấp module. Async W3 là phần chưa cài đặt của starter; sau khi thêm giới hạn đồng thời và chạy lại, matrix đủ 12 ô.

## 6. Tự đánh giá và sử dụng AI

[Kết quả tự kiểm](../../logs/final-grade.txt) báo 67/67 điểm script và S3 đạt 19/19 kiểm tra nhất quán. Ngưỡng GPU chưa hiệu chuẩn; đây không phải điểm chính thức và không thay thế đánh giá của TA hoặc vấn đáp. Manifest là thiết kế minh họa, chưa xác nhận hoạt động trên cụm thật.

Codex được sử dụng để hỗ trợ setup, chạy và đọc kết quả, gợi ý và sửa code, xây dựng thiết kế và soạn các tài liệu phân tích cùng báo cáo này. Dự đoán S2 được thống nhất trong hội thoại trước khi đo. Cần đối chiếu cách sử dụng này với [RULES.md](../../RULES.md): đề quy định AI không được viết OPTIMISE, FINDINGS, DESIGN hoặc báo cáo cá nhân thay học viên. Các tài liệu do AI soạn cần được học viên tự làm lại và kiểm chứng để đáp ứng quy định đó; không nên nộp như bài tự viết nếu chưa xử lý yêu cầu này.

## 7. Tài liệu tham khảo

- [Tài liệu và benchmark faster-whisper](https://github.com/SYSTRAN/faster-whisper#benchmark) — ước lượng tốc độ Whisper, không phải phép đo trên máy nộp.
- [Google Cloud accelerator pricing](https://cloud.google.com/products/compute/pricing/accelerator-optimized) — giá tham khảo cho máy GPU.
- [Cloudflare Workers AI pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/) — phương án dịch vụ transcription so sánh.
- [Amazon Transcribe](https://aws.amazon.com/transcribe/pricing/) — phương án dịch vụ transcription so sánh.
