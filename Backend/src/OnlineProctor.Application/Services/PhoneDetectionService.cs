using OnlineProctor.Application.DTOs.PhoneDetections;
using OnlineProctor.Application.Interfaces;
using OnlineProctor.Domain.Entities;

namespace OnlineProctor.Application.Services;

public class PhoneDetectionService : IPhoneDetectionService
{
    private readonly IPhoneDetectionRepository _repository;

    public PhoneDetectionService(IPhoneDetectionRepository repository)
    {
        _repository = repository;
    }

    public async Task<IReadOnlyList<PhoneDetectionResponse>> GetAllAsync(string? search = null, string? label = null)
    {
        var items = await _repository.GetAllAsync(search, label);
        return items.Select(MapToResponse).ToList();
    }

    public async Task<PhoneDetectionResponse?> GetByIdAsync(long id)
    {
        var item = await _repository.GetByIdAsync(id);
        return item is null ? null : MapToResponse(item);
    }

    public async Task<PhoneDetectionStatsResponse> GetStatsAsync()
    {
        var all = await _repository.GetAllAsync();
        int total = all.Count;
        int phoneCnt = all.Count(x => x.PredictedClass == 1 || string.Equals(x.PredictedLabel, "phone", StringComparison.OrdinalIgnoreCase));
        int noPhoneCnt = total - phoneCnt;

        return new PhoneDetectionStatsResponse
        {
            TotalDetections = total,
            PhoneDetectedCount = phoneCnt,
            NoPhoneCount = noPhoneCnt,
            ViolationRatePct = total > 0 ? Math.Round(phoneCnt * 100.0 / total, 2) : 0.0,
            AverageConfidence = total > 0 ? Math.Round(all.Average(x => x.ConfidenceScore), 4) : 0.0,
            AverageProcessingMs = total > 0 ? Math.Round(all.Average(x => x.ProcessingMs), 2) : 0.0,
        };
    }

    public async Task<PhoneDetectionResponse> CreateAsync(CreatePhoneDetectionRequest request)
    {
        var normalizedLabel = request.PredictedClass == 1
            || string.Equals(request.PredictedLabel, "phone", StringComparison.OrdinalIgnoreCase)
            ? "phone"
            : "no_phone";
        var predictedClass = normalizedLabel == "phone" ? 1 : 0;

        var entity = new PhoneDetection
        {
            StudentCode = string.IsNullOrWhiteSpace(request.StudentCode) ? null : request.StudentCode.Trim(),
            SessionName = string.IsNullOrWhiteSpace(request.SessionName) ? null : request.SessionName.Trim(),
            SourceType = string.IsNullOrWhiteSpace(request.SourceType) ? "upload" : request.SourceType.Trim(),
            ImageName = string.IsNullOrWhiteSpace(request.ImageName) ? null : request.ImageName.Trim(),
            PredictedLabel = normalizedLabel,
            PredictedClass = predictedClass,
            StatusLabel = string.IsNullOrWhiteSpace(request.StatusLabel)
                ? (predictedClass == 1 ? "Phát hiện sử dụng điện thoại (Cảnh báo)" : "Không sử dụng điện thoại (Hợp lệ)")
                : request.StatusLabel.Trim(),
            PhoneProbability = Math.Clamp(request.PhoneProbability, 0.0, 1.0),
            ConfidenceScore = Math.Clamp(request.ConfidenceScore, 0.0, 1.0),
            Algorithm = string.IsNullOrWhiteSpace(request.Algorithm) ? "SVMClassifier" : request.Algorithm.Trim(),
            FeatureDimension = request.FeatureDimension > 0 ? request.FeatureDimension : 2164,
            ProcessingMs = Math.Max(0.0, request.ProcessingMs),
            DetectedAt = request.DetectedAt ?? DateTime.Now,
            Note = string.IsNullOrWhiteSpace(request.Note) ? null : request.Note.Trim(),
            CreatedAt = DateTime.Now,
        };

        entity.DetectionId = await _repository.CreateAsync(entity);
        return MapToResponse(entity);
    }

    public Task<bool> DeleteAsync(long id) => _repository.DeleteAsync(id);

    private static PhoneDetectionResponse MapToResponse(PhoneDetection x) => new()
    {
        DetectionId = x.DetectionId,
        StudentCode = x.StudentCode,
        SessionName = x.SessionName,
        SourceType = x.SourceType,
        ImageName = x.ImageName,
        PredictedLabel = x.PredictedLabel,
        PredictedClass = x.PredictedClass,
        StatusLabel = x.StatusLabel,
        PhoneProbability = x.PhoneProbability,
        ConfidenceScore = x.ConfidenceScore,
        Algorithm = x.Algorithm,
        FeatureDimension = x.FeatureDimension,
        ProcessingMs = x.ProcessingMs,
        DetectedAt = x.DetectedAt,
        Note = x.Note,
        CreatedAt = x.CreatedAt,
    };
}
