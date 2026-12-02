using System.Text.Json;
using Dapper;
using Microsoft.Data.SqlClient;
using SpamGuard.Application.Interfaces;
using SpamGuard.Domain.Entities;
using SpamGuard.Infrastructure.Data;

namespace SpamGuard.Infrastructure.Repositories;

public class SpamPredictionRepository : ISpamPredictionRepository
{
    private static readonly SemaphoreSlim FallbackLock = new(1, 1);
    private static readonly string FallbackFilePath =
        Path.Combine(AppContext.BaseDirectory, "predictions_local.json");

    private readonly DbConnectionFactory _factory;

    public SpamPredictionRepository(DbConnectionFactory factory)
    {
        _factory = factory;
    }

    public async Task<IReadOnlyList<SpamPrediction>> GetAllAsync(string? search = null, string? label = null)
    {
        try
        {
            var conditions = new List<string>();
            if (!string.IsNullOrWhiteSpace(search))
            {
                conditions.Add(
                    "(ISNULL(Sender, N'') LIKE @Search OR ISNULL(Subject, N'') LIKE @Search OR BodyPreview LIKE @Search OR ISNULL(Note, N'') LIKE @Search)");
            }
            if (!string.IsNullOrWhiteSpace(label))
            {
                conditions.Add("PredictedLabel = @Label");
            }

            string sql = """
                SELECT PredictionId, Sender, Subject, BodyPreview,
                       PredictedLabel, PredictedClass, SpamProbability,
                       ConfidenceScore, RiskCode, RiskLabel, Algorithm,
                       ProcessingMs, PredictedAt, Note, CreatedAt
                FROM SpamPredictions
                """;
            if (conditions.Count > 0)
            {
                sql += " WHERE " + string.Join(" AND ", conditions);
            }
            sql += " ORDER BY PredictionId DESC;";

            using var db = _factory.CreateConnection();
            var rows = await db.QueryAsync<SpamPrediction>(sql, new
            {
                Search = $"%{search}%",
                Label = label,
            });
            return rows.ToList();
        }
        catch (SqlException)
        {
            var items = await LoadFallbackAsync();
            IEnumerable<SpamPrediction> query = items;
            if (!string.IsNullOrWhiteSpace(search))
            {
                var term = search.Trim();
                query = query.Where(x =>
                    (x.Sender?.Contains(term, StringComparison.OrdinalIgnoreCase) ?? false)
                    || (x.Subject?.Contains(term, StringComparison.OrdinalIgnoreCase) ?? false)
                    || x.BodyPreview.Contains(term, StringComparison.OrdinalIgnoreCase)
                    || (x.Note?.Contains(term, StringComparison.OrdinalIgnoreCase) ?? false));
            }
            if (!string.IsNullOrWhiteSpace(label))
            {
                query = query.Where(x => string.Equals(x.PredictedLabel, label, StringComparison.OrdinalIgnoreCase));
            }
            return query.OrderByDescending(x => x.PredictionId).ToList();
        }
    }

    public async Task<SpamPrediction?> GetByIdAsync(long id)
    {
        try
        {
            const string sql = """
                SELECT PredictionId, Sender, Subject, BodyPreview,
                       PredictedLabel, PredictedClass, SpamProbability,
                       ConfidenceScore, RiskCode, RiskLabel, Algorithm,
                       ProcessingMs, PredictedAt, Note, CreatedAt
                FROM SpamPredictions
                WHERE PredictionId = @Id;
                """;
            using var db = _factory.CreateConnection();
            return await db.QuerySingleOrDefaultAsync<SpamPrediction>(sql, new { Id = id });
        }
        catch (SqlException)
        {
            var items = await LoadFallbackAsync();
            return items.FirstOrDefault(x => x.PredictionId == id);
        }
    }

    public async Task<long> CreateAsync(SpamPrediction item)
    {
        try
        {
            const string sql = """
                INSERT INTO SpamPredictions
                    (Sender, Subject, BodyPreview, PredictedLabel, PredictedClass,
                     SpamProbability, ConfidenceScore, RiskCode, RiskLabel,
                     Algorithm, ProcessingMs, PredictedAt, Note, CreatedAt)
                OUTPUT INSERTED.PredictionId
                VALUES
                    (@Sender, @Subject, @BodyPreview, @PredictedLabel, @PredictedClass,
                     @SpamProbability, @ConfidenceScore, @RiskCode, @RiskLabel,
                     @Algorithm, @ProcessingMs, @PredictedAt, @Note, @CreatedAt);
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
                var nextId = items.Count > 0 ? items.Max(x => x.PredictionId) + 1 : 1;
                item.PredictionId = nextId;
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
            const string sql = "DELETE FROM SpamPredictions WHERE PredictionId = @Id;";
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
                var removed = items.RemoveAll(x => x.PredictionId == id);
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

    private static async Task<List<SpamPrediction>> LoadFallbackAsync()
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

    private static async Task<List<SpamPrediction>> LoadFallbackUnlockedAsync()
    {
        if (!File.Exists(FallbackFilePath))
            return new List<SpamPrediction>();
        try
        {
            var json = await File.ReadAllTextAsync(FallbackFilePath);
            return JsonSerializer.Deserialize<List<SpamPrediction>>(json) ?? new List<SpamPrediction>();
        }
        catch
        {
            return new List<SpamPrediction>();
        }
    }

    private static async Task SaveFallbackUnlockedAsync(List<SpamPrediction> items)
    {
        var json = JsonSerializer.Serialize(items, new JsonSerializerOptions { WriteIndented = true });
        await File.WriteAllTextAsync(FallbackFilePath, json);
    }
}
