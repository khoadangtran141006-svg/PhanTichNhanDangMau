
using Dapper;
using SpamGuard.Application.Interfaces;
using SpamGuard.Domain.Entities;
using SpamGuard.Infrastructure.Data;

namespace SpamGuard.Infrastructure.Repositories;

public class SpamPredictionRepository : ISpamPredictionRepository
{
    private readonly DbConnectionFactory _factory;

    public SpamPredictionRepository(DbConnectionFactory factory)
    {
        _factory = factory;
    }

    public async Task<IReadOnlyList<SpamPrediction>> GetAllAsync(
        string? search = null,
        string? label = null)
    {
        var conditions = new List<string>();

        if (!string.IsNullOrWhiteSpace(search))
        {
            conditions.Add("""
                (
                    COALESCE("Sender", '') ILIKE @Search
                    OR COALESCE("Subject", '') ILIKE @Search
                    OR "BodyPreview" ILIKE @Search
                    OR COALESCE("Note", '') ILIKE @Search
                )
                """);
        }

        if (!string.IsNullOrWhiteSpace(label))
        {
            conditions.Add("\"PredictedLabel\" = @Label");
        }

        var sql = """
            SELECT
                "PredictionId",
                "Sender",
                "Subject",
                "BodyPreview",
                "PredictedLabel",
                "PredictedClass",
                "SpamProbability",
                "ConfidenceScore",
                "RiskCode",
                "RiskLabel",
                "Algorithm",
                "ProcessingMs",
                "PredictedAt",
                "Note",
                "CreatedAt"
            FROM "SpamPredictions"
            """;

        if (conditions.Count > 0)
        {
            sql += " WHERE " + string.Join(" AND ", conditions);
        }

        sql += " ORDER BY \"PredictionId\" DESC;";

        using var db = _factory.CreateConnection();

        var rows = await db.QueryAsync<SpamPrediction>(sql, new
        {
            Search = $"%{search?.Trim()}%",
            Label = label?.Trim()
        });

        return rows.ToList();
    }

    public async Task<SpamPrediction?> GetByIdAsync(long id)
    {
        const string sql = """
            SELECT
                "PredictionId",
                "Sender",
                "Subject",
                "BodyPreview",
                "PredictedLabel",
                "PredictedClass",
                "SpamProbability",
                "ConfidenceScore",
                "RiskCode",
                "RiskLabel",
                "Algorithm",
                "ProcessingMs",
                "PredictedAt",
                "Note",
                "CreatedAt"
            FROM "SpamPredictions"
            WHERE "PredictionId" = @Id;
            """;

        using var db = _factory.CreateConnection();

        return await db.QuerySingleOrDefaultAsync<SpamPrediction>(
            sql,
            new { Id = id }
        );
    }

    public async Task<long> CreateAsync(SpamPrediction item)
    {
        const string sql = """
            INSERT INTO "SpamPredictions"
            (
                "Sender",
                "Subject",
                "BodyPreview",
                "PredictedLabel",
                "PredictedClass",
                "SpamProbability",
                "ConfidenceScore",
                "RiskCode",
                "RiskLabel",
                "Algorithm",
                "ProcessingMs",
                "PredictedAt",
                "Note",
                "CreatedAt"
            )
            VALUES
            (
                @Sender,
                @Subject,
                @BodyPreview,
                @PredictedLabel,
                @PredictedClass,
                @SpamProbability,
                @ConfidenceScore,
                @RiskCode,
                @RiskLabel,
                @Algorithm,
                @ProcessingMs,
                @PredictedAt,
                @Note,
                @CreatedAt
            )
            RETURNING "PredictionId";
            """;

        using var db = _factory.CreateConnection();

        return await db.ExecuteScalarAsync<long>(sql, item);
    }

    public async Task<bool> DeleteAsync(long id)
    {
        const string sql = """
            DELETE FROM "SpamPredictions"
            WHERE "PredictionId" = @Id;
            """;

        using var db = _factory.CreateConnection();

        var affected = await db.ExecuteAsync(sql, new { Id = id });

        return affected > 0;
    }
}
