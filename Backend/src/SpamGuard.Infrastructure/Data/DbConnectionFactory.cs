using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Configuration;
using System.Data;

namespace SpamGuard.Infrastructure.Data;

public class DbConnectionFactory
{
    private readonly string _configuredConnectionString;
    private readonly object _lock = new();
    private string? _resolvedConnectionString;

    public DbConnectionFactory(IConfiguration configuration)
    {
        _configuredConnectionString =
            configuration.GetConnectionString("DefaultConnection")
            ?? throw new InvalidOperationException("Không tìm thấy DefaultConnection.");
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
                    ? "SpamGuard"
                    : builder.InitialCatalog;

                var isLocalWindows =
                    dataSource.StartsWith(@"localhost\SQLEXPRESS", StringComparison.OrdinalIgnoreCase)
                    || dataSource.StartsWith(@".\SQLEXPRESS", StringComparison.OrdinalIgnoreCase)
                    || dataSource.Equals("localhost", StringComparison.OrdinalIgnoreCase)
                    || dataSource.StartsWith("(localdb)", StringComparison.OrdinalIgnoreCase);

                var candidates = isLocalWindows
                    ? new[]
                    {
                        dataSource,
                        @"localhost\SQLEXPRESS",
                        @"localhost\SQLEXPRESS04",
                        "localhost",
                        @"(localdb)\MSSQLLocalDB",
                    }.Distinct(StringComparer.OrdinalIgnoreCase)
                    : new[] { dataSource };

                foreach (var server in candidates)
                {
                    var masterBuilder = new SqlConnectionStringBuilder(_configuredConnectionString)
                    {
                        DataSource = server,
                        InitialCatalog = "master",
                        ConnectTimeout = isLocalWindows ? 2 : 5,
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
                    }
                }

                return _configuredConnectionString;
            }
            catch
            {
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
            IF OBJECT_ID(N'dbo.SpamPredictions', N'U') IS NULL
            BEGIN
                CREATE TABLE dbo.SpamPredictions (
                    PredictionId BIGINT IDENTITY(1,1) PRIMARY KEY,
                    Sender NVARCHAR(150) NULL,
                    Subject NVARCHAR(250) NULL,
                    BodyPreview NVARCHAR(500) NOT NULL,
                    PredictedLabel NVARCHAR(20) NOT NULL,
                    PredictedClass INT NOT NULL,
                    SpamProbability FLOAT NOT NULL,
                    ConfidenceScore FLOAT NOT NULL,
                    RiskCode NVARCHAR(40) NOT NULL,
                    RiskLabel NVARCHAR(100) NOT NULL,
                    Algorithm NVARCHAR(80) NOT NULL DEFAULT N'SVM',
                    ProcessingMs FLOAT NOT NULL DEFAULT 0,
                    PredictedAt DATETIME2 NOT NULL DEFAULT GETDATE(),
                    Note NVARCHAR(250) NULL,
                    CreatedAt DATETIME2 NOT NULL DEFAULT GETDATE()
                );
                CREATE INDEX IX_SpamPredictions_PredictedLabel ON dbo.SpamPredictions(PredictedLabel);
                CREATE INDEX IX_SpamPredictions_RiskCode ON dbo.SpamPredictions(RiskCode);
                CREATE INDEX IX_SpamPredictions_PredictedAt ON dbo.SpamPredictions(PredictedAt);
            END
            """;
        tableCmd.ExecuteNonQuery();
    }
}
