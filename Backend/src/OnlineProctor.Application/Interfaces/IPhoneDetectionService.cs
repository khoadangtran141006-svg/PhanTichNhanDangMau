using OnlineProctor.Application.DTOs.PhoneDetections;

namespace OnlineProctor.Application.Interfaces;

public interface IPhoneDetectionService
{
    Task<IReadOnlyList<PhoneDetectionResponse>> GetAllAsync(string? search = null, string? label = null);
    Task<PhoneDetectionResponse?> GetByIdAsync(long id);
    Task<PhoneDetectionStatsResponse> GetStatsAsync();
    Task<PhoneDetectionResponse> CreateAsync(CreatePhoneDetectionRequest request);
    Task<bool> DeleteAsync(long id);
}
