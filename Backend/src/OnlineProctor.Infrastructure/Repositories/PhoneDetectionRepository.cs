using System.Text.Json;
using Dapper;
using Microsoft.Data.SqlClient;
using OnlineProctor.Application.Interfaces;
using OnlineProctor.Domain.Entities;
using OnlineProctor.Infrastructure.Data;

namespace OnlineProctor.Infrastructure.Repositories;

public class PhoneDetectionRepository : IPhoneDetectionRepository
{
    private static readonly SemaphoreSlim FallbackLock = new(1, 1);
    private static readonly string FallbackFilePath =
        Path.Combine(AppContext.BaseDirectory, "detections_local.json");

    private readonly DbConnectionFactory _factory;

    public PhoneDetectionRepository(DbConnectionFactory factory)
    {
        _factory = factory;
    }

    public async Task<IReadOnlyList<PhoneDetection>> GetAllAsync(string? search = null, string? label = null)
    {
        try
        {
            var conditions = new List<string>();
            if (!string.IsNullOrWhiteSpace(search))
            {
                conditions.Add(
                    "(ISNULL(StudentCode, N'') LIKE @Search OR ISNULL(SessionName, N'') LIKE @Search OR ISNULL(ImageName, N'') LIKE @Search OR ISNULL(Note, N'') LIKE @Search)");
            }
            if (!string.IsNullOrWhiteSpace(label))
            {
                conditions.Add("PredictedLabel = @Label");
            }

            string sql = """
                SELECT DetectionId, StudentCode, SessionName, SourceType, ImageName,
                       PredictedLabel, PredictedClass, StatusLabel,
                       PhoneProbability, ConfidenceScore, Algorithm,
                       FeatureDimension, ProcessingMs, DetectedAt, Note, CreatedAt
                FROM PhoneDetections
                """;
            if (conditions.Count > 0)
            {
                sql += " WHERE " + string.Join(" AND ", conditions);
            }
            sql += " ORDER BY DetectionId DESC;";

            using var db = _factory.CreateConnection();
            var rows = await db.QueryAsync<PhoneDetection>(sql, new
            {
                Search = $"%{search}%",
                Label = label,
            });
            return rows.ToList();
        }
        catch (SqlException)
        {
            var items = await LoadFallbackAsync();
            IEnumerable<PhoneDetection> query = items;
            if (!string.IsNullOrWhiteSpace(search))
            {
                var term = search.Trim();
                query = query.Where(x =>
                    (x.StudentCode?.Contains(term, StringComparison.OrdinalIgnoreCase) ?? false)
                    || (x.SessionName?.Contains(term, StringComparison.OrdinalIgnoreCase) ?? false)
                    || (x.ImageName?.Contains(term, StringComparison.OrdinalIgnoreCase) ?? false)
                    || (x.Note?.Contains(term, StringComparison.OrdinalIgnoreCase) ?? false));
            }
            if (!string.IsNullOrWhiteSpace(label))
            {
                query = query.Where(x => string.Equals(x.PredictedLabel, label, StringComparison.OrdinalIgnoreCase));
            }
            return query.OrderByDescending(x => x.DetectionId).ToList();
        }
    }

    public async Task<PhoneDetection?> GetByIdAsync(long id)
    {
        try
        {
            const string sql = """
                SELECT DetectionId, StudentCode, SessionName, SourceType, ImageName,
                       PredictedLabel, PredictedClass, StatusLabel,
                       PhoneProbability, ConfidenceScore, Algorithm,
                       FeatureDimension, ProcessingMs, DetectedAt, Note, CreatedAt
                FROM PhoneDetections
                WHERE DetectionId = @Id;
                """;
            using var db = _factory.CreateConnection();
            return await db.QuerySingleOrDefaultAsync<PhoneDetection>(sql, new { Id = id });
        }
        catch (SqlException)
        {
            var items = await LoadFallbackAsync();
            return items.FirstOrDefault(x => x.DetectionId == id);
        }
    }

    public async Task<long> CreateAsync(PhoneDetection item)
    {
        try
        {
            const string sql = """
                INSERT INTO PhoneDetections
                    (StudentCode, SessionName, SourceType, ImageName,
                     PredictedLabel, PredictedClass, StatusLabel,
                     PhoneProbability, ConfidenceScore, Algorithm,
                     FeatureDimension, ProcessingMs, DetectedAt, Note, CreatedAt)
                OUTPUT INSERTED.DetectionId
                VALUES
                    (@StudentCode, @SessionName, @SourceType, @ImageName,
                     @PredictedLabel, @PredictedClass, @StatusLabel,
                     @PhoneProbability, @ConfidenceScore, @Algorithm,
                     @FeatureDimension, @ProcessingMs, @DetectedAt, @Note, @CreatedAt);
                """;
            using var db = _factory.CreateConnection();
            return await db.ExecuteScalarAsync<long>(sql, item);
        }
        catch (SqlException)
        {
            await FallbackLock.WaitAsync();
            try
            {
                var items = await LoadFallbackUnlockedAsync();
                var nextId = items.Count > 0 ? items.Max(x => x.DetectionId) + 1 : 1;
                item.DetectionId = nextId;
                items.Insert(0, item);
                await SaveFallbackUnlockedAsync(items);
                return nextId;
            }
            finally
            {
                FallbackLock.Release();
            }
        }
    }

    public async Task<bool> DeleteAsync(long id)
    {
        try
        {
            const string sql = "DELETE FROM PhoneDetections WHERE DetectionId = @Id;";
            using var db = _factory.CreateConnection();
            var affected = await db.ExecuteAsync(sql, new { Id = id });
            return affected > 0;
        }
        catch (SqlException)
        {
            await FallbackLock.WaitAsync();
            try
            {
                var items = await LoadFallbackUnlockedAsync();
                var removed = items.RemoveAll(x => x.DetectionId == id);
                if (removed > 0)
                {
                    await SaveFallbackUnlockedAsync(items);
                    return true;
                }
                return false;
            }
            finally
            {
                FallbackLock.Release();
            }
        }
    }

    private static async Task<List<PhoneDetection>> LoadFallbackAsync()
    {
        await FallbackLock.WaitAsync();
        try
        {
            return await LoadFallbackUnlockedAsync();
        }
        finally
        {
            FallbackLock.Release();
        }
    }

    private static async Task<List<PhoneDetection>> LoadFallbackUnlockedAsync()
    {
        if (!File.Exists(FallbackFilePath))
        {
            return new List<PhoneDetection>();
        }
        try
        {
            var json = await File.ReadAllTextAsync(FallbackFilePath);
            return JsonSerializer.Deserialize<List<PhoneDetection>>(json) ?? new List<PhoneDetection>();
        }
        catch
        {
            return new List<PhoneDetection>();
        }
    }

    private static async Task SaveFallbackUnlockedAsync(List<PhoneDetection> items)
    {
        var json = JsonSerializer.Serialize(items, new JsonSerializerOptions { WriteIndented = true });
        await File.WriteAllTextAsync(FallbackFilePath, json);
    }
}
