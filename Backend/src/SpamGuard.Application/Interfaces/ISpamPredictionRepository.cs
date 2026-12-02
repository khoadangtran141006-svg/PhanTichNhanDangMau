using SpamGuard.Domain.Entities;

namespace SpamGuard.Application.Interfaces;

public interface ISpamPredictionRepository
{
    Task<IReadOnlyList<SpamPrediction>> GetAllAsync(string? search = null, string? label = null);
    Task<SpamPrediction?> GetByIdAsync(long id);
    Task<long> CreateAsync(SpamPrediction item);
    Task<bool> DeleteAsync(long id);
}
