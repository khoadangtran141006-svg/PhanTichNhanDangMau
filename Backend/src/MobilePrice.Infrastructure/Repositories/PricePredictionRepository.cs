using Dapper;
using MobilePrice.Application.Interfaces;
using MobilePrice.Domain.Entities;
using MobilePrice.Infrastructure.Data;

namespace MobilePrice.Infrastructure.Repositories;

public class PricePredictionRepository : IPricePredictionRepository
{
    private readonly DbConnectionFactory _factory;

    public PricePredictionRepository(DbConnectionFactory factory)
    {
        _factory = factory;
    }

    public async Task<IReadOnlyList<PricePrediction>> GetAllAsync(string? search = null, string? segment = null)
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

    public async Task<PricePrediction?> GetByIdAsync(long id)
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

    public async Task<long> CreateAsync(PricePrediction item)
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

    public async Task<bool> DeleteAsync(long id)
    {
        const string sql = "DELETE FROM PricePredictions WHERE PredictionId = @Id;";
        using var db = _factory.CreateConnection();
        return await db.ExecuteAsync(sql, new { Id = id }) > 0;
    }
}
