using SpamGuard.Application.DTOs.SpamPredictions;

namespace SpamGuard.Application.Interfaces;

public interface ISpamPredictionService
{
    Task<IReadOnlyList<SpamPredictionResponse>> GetAllAsync(string? search = null, string? label = null);
    Task<SpamPredictionResponse?> GetByIdAsync(long id);
    Task<SpamPredictionStatsResponse> GetStatsAsync();
    Task<SpamPredictionResponse> CreateAsync(CreateSpamPredictionRequest request);
    Task<bool> DeleteAsync(long id);
}
