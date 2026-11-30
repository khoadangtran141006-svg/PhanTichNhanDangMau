using System.Text.Json;
using Dapper;
using Microsoft.Data.SqlClient;
using MobilePrice.Application.Interfaces;
using MobilePrice.Domain.Entities;
using MobilePrice.Infrastructure.Data;

namespace MobilePrice.Infrastructure.Repositories;

public class PricePredictionRepository : IPricePredictionRepository
{
    private static readonly SemaphoreSlim FallbackLock = new(1, 1);
    private static readonly string FallbackFilePath =
        Path.Combine(AppContext.BaseDirectory, "predictions_local.json");

    private readonly DbConnectionFactory _factory;

    public PricePredictionRepository(DbConnectionFactory factory)
    {
        _factory = factory;
    }

    public async Task<IReadOnlyList<PricePrediction>> GetAllAsync(string? search = null, string? segment = null)
    {
        try
        {
            var conditions = new List<string>();
            if (!string.IsNullOrWhiteSpace(search))
            {
                conditions.Add("(Brand LIKE @Search OR ISNULL(ModelName, N'') LIKE @Search OR ProcessorBrand LIKE @Search OR ISNULL(Note, N'') LIKE @Search)");
            }
            if (!string.IsNullOrWhiteSpace(segment))
            {
                conditions.Add("SegmentCode = @Segment");
            }

            string sql = """
                SELECT PredictionId, Brand, ModelName, ProcessorBrand,
                       RamGb, StorageGb, BatteryMah, ScreenInches,
                       BackCamMp, FrontCamMp, WeightG, LaunchedYear,
                       PredictedPriceUsd, PredictedPriceVnd, MinPriceUsd, MaxPriceUsd,
                       SegmentCode, SegmentLabel, Algorithm, ConfidenceScore,
                       PredictedAt, Note, CreatedAt
                FROM PricePredictions
                """;
            if (conditions.Count > 0)
            {
                sql += " WHERE " + string.Join(" AND ", conditions);
            }
            sql += " ORDER BY PredictionId DESC;";

            using var db = _factory.CreateConnection();
            var rows = await db.QueryAsync<PricePrediction>(sql, new
            {
                Search = $"%{search}%",
                Segment = segment
            });
            return rows.ToList();
        }
        catch (SqlException)
        {
            var items = await LoadFallbackAsync();
            IEnumerable<PricePrediction> query = items;
            if (!string.IsNullOrWhiteSpace(search))
            {
                var term = search.Trim();
                query = query.Where(x =>
                    x.Brand.Contains(term, StringComparison.OrdinalIgnoreCase)
                    || (x.ModelName?.Contains(term, StringComparison.OrdinalIgnoreCase) ?? false)
                    || x.ProcessorBrand.Contains(term, StringComparison.OrdinalIgnoreCase)
                    || (x.Note?.Contains(term, StringComparison.OrdinalIgnoreCase) ?? false));
            }
            if (!string.IsNullOrWhiteSpace(segment))
            {
                query = query.Where(x => string.Equals(x.SegmentCode, segment, StringComparison.OrdinalIgnoreCase));
            }
            return query.OrderByDescending(x => x.PredictionId).ToList();
        }
    }

    public async Task<PricePrediction?> GetByIdAsync(long id)
    {
        try
        {
            const string sql = """
                SELECT PredictionId, Brand, ModelName, ProcessorBrand,
                       RamGb, StorageGb, BatteryMah, ScreenInches,
                       BackCamMp, FrontCamMp, WeightG, LaunchedYear,
                       PredictedPriceUsd, PredictedPriceVnd, MinPriceUsd, MaxPriceUsd,
                       SegmentCode, SegmentLabel, Algorithm, ConfidenceScore,
                       PredictedAt, Note, CreatedAt
                FROM PricePredictions
                WHERE PredictionId = @Id;
                """;
            using var db = _factory.CreateConnection();
            return await db.QuerySingleOrDefaultAsync<PricePrediction>(sql, new { Id = id });
        }
        catch (SqlException)
        {
            var items = await LoadFallbackAsync();
            return items.FirstOrDefault(x => x.PredictionId == id);
        }
    }

    public async Task<long> CreateAsync(PricePrediction item)
    {
        try
        {
            const string sql = """
                INSERT INTO PricePredictions
                    (Brand, ModelName, ProcessorBrand,
                     RamGb, StorageGb, BatteryMah, ScreenInches,
                     BackCamMp, FrontCamMp, WeightG, LaunchedYear,
                     PredictedPriceUsd, PredictedPriceVnd, MinPriceUsd, MaxPriceUsd,
                     SegmentCode, SegmentLabel, Algorithm, ConfidenceScore,
                     PredictedAt, Note, CreatedAt)
                OUTPUT INSERTED.PredictionId
                VALUES
                    (@Brand, @ModelName, @ProcessorBrand,
                     @RamGb, @StorageGb, @BatteryMah, @ScreenInches,
                     @BackCamMp, @FrontCamMp, @WeightG, @LaunchedYear,
                     @PredictedPriceUsd, @PredictedPriceVnd, @MinPriceUsd, @MaxPriceUsd,
                     @SegmentCode, @SegmentLabel, @Algorithm, @ConfidenceScore,
                     @PredictedAt, @Note, @CreatedAt);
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
            const string sql = "DELETE FROM PricePredictions WHERE PredictionId = @Id;";
            using var db = _factory.CreateConnection();
            return await db.ExecuteAsync(sql, new { Id = id }) > 0;
        }
        catch (SqlException)
        {
            await FallbackLock.WaitAsync();
            try
            {
                var items = await LoadFallbackUnlockedAsync();
                var removed = items.RemoveAll(x => x.PredictionId == id) > 0;
                if (removed)
                {
                    await SaveFallbackUnlockedAsync(items);
                }
                return removed;
            }
            finally
            {
                FallbackLock.Release();
            }
        }
    }

    private static async Task<List<PricePrediction>> LoadFallbackAsync()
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

    private static async Task<List<PricePrediction>> LoadFallbackUnlockedAsync()
    {
        if (!File.Exists(FallbackFilePath))
        {
            return new List<PricePrediction>();
        }
        try
        {
            var json = await File.ReadAllTextAsync(FallbackFilePath);
            return JsonSerializer.Deserialize<List<PricePrediction>>(json) ?? new List<PricePrediction>();
        }
        catch
        {
            return new List<PricePrediction>();
        }
    }

    private static async Task SaveFallbackUnlockedAsync(List<PricePrediction> items)
    {
        var json = JsonSerializer.Serialize(items, new JsonSerializerOptions { WriteIndented = true });
        await File.WriteAllTextAsync(FallbackFilePath, json);
    }
}
