# LDA Call Transcriptor

## 1. Ứng dụng và tải

LDA Call Transcriptor ghi âm cuộc gọi tổng đài và chuyển âm thanh thành văn bản sau khi cuộc gọi kết thúc. Transcript phân biệt lời của nhân viên và khách hàng; nhân viên có quyền có thể tìm kiếm transcript và nghe lại bản ghi âm.

Tôi giả định hệ thống phục vụ một tổng đài lớn tại Việt Nam. Ở trạng thái ban đầu, ứng dụng xử lý khoảng 5 cuộc gọi đồng thời; thiết kế mới hướng đến mức cao nhất khoảng 500 cuộc gọi đồng thời, tức 100 lần mức ban đầu. Tải thông thường sau khi mở rộng là khoảng 40–100 cuộc gọi đồng thời. Mức 500 cuộc gọi có thể xuất hiện trong khoảng 2 giờ/ngày, vào 1–3 ngày trong mỗi quý; phép tính chi phí bên dưới dùng 3 ngày để dự trù. Các con số này là giả định, chưa phải dữ liệu vận hành.

Thời lượng cuộc gọi thay đổi từ vài giây đến khoảng 10 phút; tôi lấy trung bình 5 phút. Nhân viên có thể đánh dấu cuộc gọi khẩn khi thấy cần thiết, kể cả theo yêu cầu của khách hàng. Tôi giả định 5% cuộc gọi là khẩn, với tỷ lệ có thể thay đổi.

- Mục tiêu thông thường: 95% transcript sẵn sàng trong vòng 10 phút sau khi cuộc gọi kết thúc.
- Mục tiêu khẩn: 95% transcript sẵn sàng trong vòng 2 phút sau khi cuộc gọi kết thúc.
- Bản ghi âm và transcript được giữ trong 30 ngày. Đây là giả định thiết kế; thời hạn pháp lý thực tế cần được xác minh.

## 2. Nút thắt và bằng chứng

Tôi dự đoán nhận dạng giọng nói là bước tốn GPU, trong khi ghi và đọc audio, lưu kết quả và truy cập hàng đợi chủ yếu phụ thuộc IO. Điều này cần được xác nhận bằng phép đo trên workload tiếng Việt thực tế.

Trong [S1](../../results/s1.json), RTX 4060 Ti đạt 9.941,59 ảnh/giây trên mô hình phân loại ảnh. Đây không phải throughput của Whisper. Lượt đo dùng cache ảnh tiền xử lý; thời gian tạo cache không nằm trong cold start do benchmark báo cáo. Một lần đo riêng việc tạo cache mất 0,743 giây và cache chiếm 98.304.000 byte ([log](../../logs/s1-loader-timing.txt)). Không thể dùng cold start 0,165 giây của mô hình ảnh làm cold start đã xác minh của Whisper.

Trong mô phỏng S2, policy theo hàng đợi đạt p95 chờ 1 giây và dùng 560 worker-giây; policy CPU đạt p95 217 giây và dùng 303 worker-giây ([queue](../../results/s2/autoscale_queue_sim.json), [CPU](../../results/s2/autoscale_cpu_sim.json)). Policy hàng đợi dùng nhiều worker hơn nhưng giảm thời gian chờ trong trace này; đây là mô phỏng, không phải kết quả của dịch vụ transcription thật.

Để ước lượng tốc độ transcription, tôi dùng benchmark ngoài: faster-whisper báo cáo Whisper large-v2 xử lý 13 phút âm thanh trong 63 giây trên RTX 3070 Ti, FP16 và không batching. Kết quả này không phải phép đo của tôi và không trực tiếp chứng minh hiệu năng trên NVIDIA L4 hoặc audio tiếng Việt. [Nguồn benchmark](https://github.com/SYSTRAN/faster-whisper#benchmark).

## 3. Sizing

Tôi giả định mỗi cuộc gọi được ghi thành hai kênh riêng, một cho nhân viên và một cho khách hàng. Nếu xử lý cả hai kênh riêng biệt trong toàn bộ thời lượng, một cuộc gọi 5 phút tương ứng 10 phút audio cần xử lý.

```text
Throughput tham khảo = 13 / 63 ≈ 0,206 phút audio/giây GPU
Thời gian xử lý giả định = 10 / 0,206 ≈ 48,46 giây/cuộc gọi
Tải hoàn thành lúc peak = 500 / 5 ≈ 100 cuộc gọi/phút ≈ 1,667 job/giây
Số worker peak = ceil(1,667 × 48,46 / 0,7) = 116
```

Phép tính giả định cuộc gọi kết thúc đều, mỗi worker xử lý một job, và throughput từ benchmark ngoài áp dụng được cho phần xử lý hai kênh. Mục tiêu sử dụng 70% tạo khoảng trống cho biến động, nhưng tự nó không đảm bảo SLO. Với tải thông thường lên đến 100 cuộc gọi đồng thời, cùng cách tính cho khoảng 24 worker. Sáu worker trong số 24 được dành cho công việc khẩn; số lượng này cần thay đổi nếu tỷ lệ khẩn hoặc thời lượng tăng.

Hệ thống dự báo số cuộc gọi sắp kết thúc từ số cuộc gọi đang hoạt động, thời lượng và thống kê gần đây. Nếu dự báo cao hơn khả năng phục vụ, hệ thống khởi động thêm worker trước khi job đến. Hàng đợi và tuổi của job khẩn là tín hiệu dự phòng. Giới hạn GPU, thời gian khởi động model và sai số dự báo cần được tính khi triển khai thực tế.

Sizing hai tầng tại λ = 1,667 job/giây, với `replicas = ceil(λ × share / (X × ρ))`:

| Tầng | Công suất X / replica | ρ | Replica peak | Thời gian W | `L = λW` |
|---|---:|---:|---:|---:|---:|
| Điều phối job, CPU/IO | 2 job/giây, giả định | 0,7 | 2 | 0,1 giây, giả định | 0,167 job |
| Transcription, GPU | 1/48,46 job/giây, ước lượng ngoài | 0,7 | 116 | 48,46 giây, ước lượng | 80,77 job |

`L` ở tầng GPU là số job trung bình đang được xử lý trong mô hình ổn định, không phải p95 thời gian chờ. Để lập kế hoạch, giả sử một worker Whisper mất 30 giây từ lúc được yêu cầu đến khi Ready. Khi đó `λ × T_cold ≈ 1,667 × 30 = 50` job mới có thể đến trong lúc chờ worker; các worker đã Ready vẫn tiếp tục xử lý một phần tải. **30 giây là giả định chưa đo**, không phải cold start 0,165 giây của mô hình ảnh S1. Mô phỏng hoặc phép đo thực tế cần kiểm tra cả burst và khả năng đạt hai SLO.

## 4. Kiến trúc

```mermaid
flowchart LR
    C[Cuộc gọi đang diễn ra] --> R[Ghi âm hai kênh]
    R --> S[(Lưu âm thanh)]
    R --> J[Tạo job khi cuộc gọi kết thúc]
    J --> Q{Hàng đợi}
    Q -->|Khẩn| U[Worker ưu tiên]
    Q -->|Thông thường| W[Worker thông thường]
    U --> G[Whisper trên GPU]
    W --> G
    G --> T[(Lưu transcript)]
    T --> A[Nhân viên xem và tìm kiếm]
    P[Dự báo từ cuộc gọi đang diễn ra] --> X[Bộ điều khiển scale]
    Q --> X
    X --> U
    X --> W
```

Audio được lưu trước khi tạo job. Hàng đợi ưu tiên công việc khẩn; nếu quá tải, audio đã lưu được giữ lại và transcript thông thường có thể trễ. Nhân viên được cảnh báo khi chất lượng transcript đáng ngờ. Quyền truy cập và tìm kiếm được giới hạn theo vai trò.

## 5. GPU và chia sẻ

Tôi chọn Whisper large-v2 làm model tham khảo vì có benchmark công khai cho model này. Phương án chính thuê máy GPU và chạy worker do mình quản lý; bắt đầu với một GPU riêng cho mỗi worker để giới hạn tài nguyên và công suất dễ hiểu. Một lựa chọn giá tham khảo là máy GCP `g2-standard-4` với NVIDIA L4. Cần đo lại Whisper trên loại GPU thực tế, kiểm tra quota và khả năng cấp GPU khi có peak. Namespace transcription có quota thiết kế 116 GPU; nhóm khác phải dùng quota riêng. Sáu GPU Ready dành cho hàng đợi khẩn trong 24 GPU tối thiểu.

## 6. Kubernetes manifests

Các file mô tả hai Deployment worker ([worker-deployments.yaml](manifests/worker-deployments.yaml)), scale theo hàng đợi Redis với KEDA ([queue-scaling.yaml](manifests/queue-scaling.yaml)), và quota namespace 116 GPU ([gpu-quota.yaml](manifests/gpu-quota.yaml)). Mỗi worker yêu cầu một GPU nguyên số. Worker phải xóa cờ readiness khi bắt đầu và chỉ tạo `/tmp/model-ready` sau khi model đã tải thành công; startup probe và readiness probe kiểm tra cờ này.

Đây là **manifest thiết kế, chưa phải hệ thống có thể triển khai**: image là placeholder, chưa có mã worker, Redis, lưu trữ audio, bộ dự báo hay cảnh báo tuổi job. KEDA chỉ minh họa scale theo độ dài hàng đợi. Hai Deployment có thể cùng yêu cầu vượt quota; quota giới hạn tổng nhưng không tự ưu tiên pod khẩn hoặc giải phóng GPU từ worker thường. Muốn đảm bảo ưu tiên khi chạm quota cần bổ sung cơ chế phân bổ và kiểm thử. Năng lực cấp GPU và tính năng cần thiết của cụm cũng phải được xác minh.

## 7. Khi hệ thống gặp sự cố

| Sự cố | Phát hiện | Phản ứng |
|---|---|---|
| Nhiều cuộc gọi kết thúc cùng lúc, hàng đợi khẩn tăng | Tuổi job khẩn và số job đang chờ tăng | Ưu tiên job khẩn, khởi động thêm worker và cảnh báo khi có nguy cơ trễ |
| Worker hết bộ nhớ GPU hoặc tải model thất bại | Worker không Ready, lỗi xử lý hoặc tỷ lệ retry tăng | Giữ lại audio, thử lại job; đưa job lỗi lặp lại sang hàng riêng để điều tra |
| Audio thiếu kênh, lỗi hoặc quá nhiễu | Kiểm tra file và lỗi xử lý; theo dõi cảnh báo chất lượng | Đánh dấu cần xem lại và báo nhân viên; không trình bày transcript lỗi như kết quả chắc chắn |

## 8. Chi phí và phương án khác

Với giả định 24 GPU luôn sẵn sàng và 116 GPU trong hai giờ peak:

```text
Ngày bình thường = 24 × 24 = 576 GPU-giờ
Ngày peak         = 24 × 22 + 116 × 2 = 760 GPU-giờ
```

Giá tham khảo công bố cho `g2-standard-4` tại Iowa là khoảng 0,707 USD/giờ. Theo giá này, máy GPU có giá khoảng 407 USD/ngày bình thường hoặc 537 USD/ngày peak. Chưa tính lưu trữ, mạng và các tầng khác; giá ở khu vực gần Việt Nam có thể khác. [Giá GCP](https://cloud.google.com/products/compute/pricing/accelerator-optimized).

Giả sử bình thường có trung bình 70 cuộc gọi đồng thời suốt 24 giờ, mỗi cuộc kéo dài 5 phút: `70 × 24 × 60 / 5 = 20.160` cuộc gọi/ngày. Một ngày peak có thêm `(500 − 70) × 2 × 60 / 5 = 10.320` cuộc gọi. Với 3 ngày peak trong 90 ngày, trung bình là 20.504 cuộc gọi/ngày và `576 + (760 − 576) × 3 / 90 ≈ 582,13` GPU-giờ/ngày. Ở giá trên, chi phí **máy GPU** ước tính `582,13 × 0,706832276 / 20.504 × 1.000 ≈ 20,07 USD/1.000 cuộc gọi`. Đây là ví dụ theo các giả định, chưa gồm chi phí điều phối CPU, audio storage, mạng hoặc vận hành. Nếu tải ban đêm thấp hơn, chi phí trên mỗi cuộc gọi sẽ khác; nếu scale xuống dưới 24 worker, tổng chi phí cũng thay đổi.

Một phương án khác là dùng dịch vụ transcription được quản lý, chẳng hạn Cloudflare Workers AI hoặc Amazon Transcribe, thay vì giữ GPU sẵn sàng cả ngày. Cloudflare công bố giá tham khảo khoảng 0,0005 USD/phút audio cho Whisper large-v3-turbo; 10 phút audio xử lý riêng hai kênh tương ứng khoảng 0,005 USD/cuộc gọi trước các chi phí khác. Giá trị này không chứng minh rằng hai kiến trúc có cùng độ chính xác hoặc thời gian đáp ứng. Cần kiểm tra quyền riêng tư, hỗ trợ tiếng Việt, giới hạn audio, quota và deadline trước khi chọn. [Giá Cloudflare Workers AI](https://developers.cloudflare.com/workers-ai/platform/pricing/), [Amazon Transcribe](https://aws.amazon.com/transcribe/pricing/).
