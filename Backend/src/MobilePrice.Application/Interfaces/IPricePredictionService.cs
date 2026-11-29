using MobilePrice.Application.DTOs.PricePredictions;

namespace MobilePrice.Application.Interfaces;

public interface IPricePredictionService
{
    Task<IReadOnlyList<PricePredictionResponse>> GetAllAsync(string? search = null, string? segment = null);
    Task<PricePredictionResponse?> GetByIdAsync(long id);
    Task<PricePredictionResponse> CreateAsync(CreatePricePredictionRequest request);
    Task<bool> DeleteAsync(long id);
    Task<PricePredictionStatsResponse> GetStatsAsync();
}
