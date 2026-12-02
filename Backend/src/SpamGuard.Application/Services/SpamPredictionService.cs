using SpamGuard.Application.DTOs.SpamPredictions;
using SpamGuard.Application.Interfaces;
using SpamGuard.Domain.Entities;

namespace SpamGuard.Application.Services;

public class SpamPredictionService : ISpamPredictionService
{
    private readonly ISpamPredictionRepository _repository;

    public SpamPredictionService(ISpamPredictionRepository repository)
    {
        _repository = repository;
    }

    public async Task<IReadOnlyList<SpamPredictionResponse>> GetAllAsync(string? search = null, string? label = null)
    {
        var list = await _repository.GetAllAsync(search, label);
        return list.Select(MapToResponse).ToList();
    }

    public async Task<SpamPredictionResponse?> GetByIdAsync(long id)
    {
        var item = await _repository.GetByIdAsync(id);
        return item is null ? null : MapToResponse(item);
    }

    public async Task<SpamPredictionStatsResponse> GetStatsAsync()
    {
        var all = await _repository.GetAllAsync();
        int total = all.Count;
        int spam = all.Count(x => x.PredictedClass == 1 || string.Equals(x.PredictedLabel, "spam", StringComparison.OrdinalIgnoreCase));
        int ham = total - spam;

        return new SpamPredictionStatsResponse
        {
            TotalPredictions = total,
            SpamCount = spam,
            HamCount = ham,
            SpamRatePct = total > 0 ? Math.Round(spam * 100.0 / total, 2) : 0.0,
            AverageConfidence = total > 0 ? Math.Round(all.Average(x => x.ConfidenceScore), 4) : 0.0,
        };
    }

    public async Task<SpamPredictionResponse> CreateAsync(CreateSpamPredictionRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.BodyPreview) && string.IsNullOrWhiteSpace(request.Subject))
        {
            throw new ArgumentException("Nội dung hoặc tiêu đề email không được để trống.");
        }

        var isSpam = request.PredictedClass == 1 || string.Equals(request.PredictedLabel, "spam", StringComparison.OrdinalIgnoreCase);
        var entity = new SpamPrediction
        {
            Sender = string.IsNullOrWhiteSpace(request.Sender) ? null : request.Sender.Trim(),
            Subject = string.IsNullOrWhiteSpace(request.Subject) ? null : request.Subject.Trim(),
            BodyPreview = string.IsNullOrWhiteSpace(request.BodyPreview) ? (request.Subject ?? string.Empty).Trim() : request.BodyPreview.Trim(),
            PredictedLabel = isSpam ? "spam" : "ham",
            PredictedClass = isSpam ? 1 : 0,
            SpamProbability = Math.Clamp(request.SpamProbability, 0.0, 1.0),
            ConfidenceScore = Math.Clamp(request.ConfidenceScore, 0.0, 1.0),
            RiskCode = string.IsNullOrWhiteSpace(request.RiskCode) ? (isSpam ? "SpamAlert" : "SafeHam") : request.RiskCode.Trim(),
            RiskLabel = string.IsNullOrWhiteSpace(request.RiskLabel) ? (isSpam ? "Thư rác / Lừa đảo (Spam)" : "Email Hợp lệ (Ham)") : request.RiskLabel.Trim(),
            Algorithm = string.IsNullOrWhiteSpace(request.Algorithm) ? "SVM" : request.Algorithm.Trim(),
            ProcessingMs = Math.Max(0.0, request.ProcessingMs),
            PredictedAt = request.PredictedAt ?? DateTime.Now,
            Note = string.IsNullOrWhiteSpace(request.Note) ? null : request.Note.Trim(),
            CreatedAt = DateTime.Now,
        };

        entity.PredictionId = await _repository.CreateAsync(entity);
        return MapToResponse(entity);
    }

    public Task<bool> DeleteAsync(long id) => _repository.DeleteAsync(id);

    private static SpamPredictionResponse MapToResponse(SpamPrediction x) => new()
    {
        PredictionId = x.PredictionId,
        Sender = x.Sender,
        Subject = x.Subject,
        BodyPreview = x.BodyPreview,
        PredictedLabel = x.PredictedLabel,
        PredictedClass = x.PredictedClass,
        SpamProbability = x.SpamProbability,
        ConfidenceScore = x.ConfidenceScore,
        RiskCode = x.RiskCode,
        RiskLabel = x.RiskLabel,
        Algorithm = x.Algorithm,
        ProcessingMs = x.ProcessingMs,
        PredictedAt = x.PredictedAt,
        Note = x.Note,
        CreatedAt = x.CreatedAt,
    };
}
