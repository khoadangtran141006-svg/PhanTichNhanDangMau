using OnlineProctor.Domain.Entities;

namespace OnlineProctor.Application.Interfaces;

public interface IPhoneDetectionRepository
{
    Task<IReadOnlyList<PhoneDetection>> GetAllAsync(string? search = null, string? label = null);
    Task<PhoneDetection?> GetByIdAsync(long id);
    Task<long> CreateAsync(PhoneDetection item);
    Task<bool> DeleteAsync(long id);
}
