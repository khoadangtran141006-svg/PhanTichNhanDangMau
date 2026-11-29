using MobilePrice.Domain.Entities;

namespace MobilePrice.Application.Interfaces;

public interface IPricePredictionRepository
{
    Task<IReadOnlyList<PricePrediction>> GetAllAsync(string? search = null, string? segment = null);
    Task<PricePrediction?> GetByIdAsync(long id);
    Task<long> CreateAsync(PricePrediction item);
    Task<bool> DeleteAsync(long id);
}
