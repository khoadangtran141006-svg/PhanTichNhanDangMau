using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Configuration;
using System.Data;

namespace MobilePrice.Infrastructure.Data;

public class DbConnectionFactory
{
    private readonly string _configuredConnectionString;
    private readonly object _lock = new();
    private string? _resolvedConnectionString;

    public DbConnectionFactory(IConfiguration configuration)
    {
        _configuredConnectionString =
            configuration.GetConnectionString("DefaultConnection")
            ?? throw new InvalidOperationException(
                "Không tìm thấy DefaultConnection.");
    }

    public IDbConnection CreateConnection()
    {
        return new SqlConnection(ResolveConnectionString());
    }

    private string ResolveConnectionString()
    {
        if (_resolvedConnectionString is not null)
            return _resolvedConnectionString;

        lock (_lock)
        {
            if (_resolvedConnectionString is not null)
                return _resolvedConnectionString;

            try
            {
                var builder = new SqlConnectionStringBuilder(_configuredConnectionString);
                var dataSource = builder.DataSource ?? string.Empty;
                var targetDb = string.IsNullOrWhiteSpace(builder.InitialCatalog)
                    ? "MobilePrice"
                    : builder.InitialCatalog;

                if (dataSource.StartsWith(@"localhost\SQLEXPRESS", StringComparison.OrdinalIgnoreCase)
                    || dataSource.StartsWith(@".\SQLEXPRESS", StringComparison.OrdinalIgnoreCase)
                    || dataSource.Equals("localhost", StringComparison.OrdinalIgnoreCase))
                {
                    var candidates = new[]
                    {
                        dataSource,
                        @"localhost\SQLEXPRESS",
                        @"localhost\SQLEXPRESS04",
                        "localhost",
                        @"(localdb)\MSSQLLocalDB",
                    }.Distinct(StringComparer.OrdinalIgnoreCase);

                    foreach (var server in candidates)
                    {
                        var masterBuilder = new SqlConnectionStringBuilder(_configuredConnectionString)
                        {
                            DataSource = server,
                            InitialCatalog = "master",
                            ConnectTimeout = 2,
                        };
                        try
                        {
                            using var masterConn = new SqlConnection(masterBuilder.ConnectionString);
                            masterConn.Open();
                            EnsureSchema(masterConn, server, targetDb);

                            var finalBuilder = new SqlConnectionStringBuilder(_configuredConnectionString)
                            {
                                DataSource = server,
                                InitialCatalog = targetDb,
                            };
                            _resolvedConnectionString = finalBuilder.ConnectionString;
                            return _resolvedConnectionString;
                        }
                        catch (SqlException)
                        {
                            // Thử tiếp instance SQL Server cục bộ tiếp theo
                        }
                    }

                    return _configuredConnectionString;
                }
            }
            catch
            {
                // Dùng chuỗi kết nối gốc nếu không phân tích được
            }

            _resolvedConnectionString = _configuredConnectionString;
            return _resolvedConnectionString;
        }
    }

    private void EnsureSchema(SqlConnection masterConn, string server, string dbName)
    {
        using (var createDbCmd = masterConn.CreateCommand())
        {
            createDbCmd.CommandText = $"""
                IF NOT EXISTS (SELECT name FROM sys.databases WHERE name = N'{dbName.Replace("'", "''")}')
                BEGIN
                    CREATE DATABASE [{dbName.Replace("]", "]]")}];
                END
                """;
            createDbCmd.ExecuteNonQuery();
        }

        var dbBuilder = new SqlConnectionStringBuilder(_configuredConnectionString)
        {
            DataSource = server,
            InitialCatalog = dbName,
            ConnectTimeout = 3,
        };
        using var dbConn = new SqlConnection(dbBuilder.ConnectionString);
        dbConn.Open();
        using var tableCmd = dbConn.CreateCommand();
        tableCmd.CommandText = """
            IF OBJECT_ID(N'dbo.PricePredictions', N'U') IS NULL
            BEGIN
                CREATE TABLE dbo.PricePredictions (
                    PredictionId BIGINT IDENTITY(1,1) PRIMARY KEY,
                    Brand NVARCHAR(60) NOT NULL,
                    ModelName NVARCHAR(120) NULL,
                    ProcessorBrand NVARCHAR(60) NOT NULL,
                    RamGb FLOAT NOT NULL,
                    StorageGb FLOAT NOT NULL,
                    BatteryMah INT NOT NULL,
                    ScreenInches FLOAT NOT NULL,
                    BackCamMp FLOAT NOT NULL,
                    FrontCamMp FLOAT NOT NULL,
                    WeightG FLOAT NOT NULL,
                    LaunchedYear INT NOT NULL,
                    PredictedPriceUsd FLOAT NOT NULL,
                    PredictedPriceVnd FLOAT NOT NULL,
                    MinPriceUsd FLOAT NULL,
                    MaxPriceUsd FLOAT NULL,
                    SegmentCode NVARCHAR(30) NOT NULL,
                    SegmentLabel NVARCHAR(80) NOT NULL,
                    Algorithm NVARCHAR(80) NOT NULL DEFAULT N'RandomForestRegressor',
                    ConfidenceScore FLOAT NOT NULL DEFAULT 0.90,
                    PredictedAt DATETIME2 NOT NULL DEFAULT GETDATE(),
                    Note NVARCHAR(250) NULL,
                    CreatedAt DATETIME2 NOT NULL DEFAULT GETDATE()
                );
                CREATE INDEX IX_PricePredictions_Brand ON dbo.PricePredictions(Brand);
                CREATE INDEX IX_PricePredictions_SegmentCode ON dbo.PricePredictions(SegmentCode);
                CREATE INDEX IX_PricePredictions_PredictedAt ON dbo.PricePredictions(PredictedAt);
            END
            """;
        tableCmd.ExecuteNonQuery();
    }
}
