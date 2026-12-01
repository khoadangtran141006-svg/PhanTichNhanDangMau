using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Configuration;
using System.Data;

namespace OnlineProctor.Infrastructure.Data;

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
                    ? "OnlineProctor"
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
                            // Thử instance SQL Server cục bộ kế tiếp
                        }
                    }

                    return _configuredConnectionString;
                }
            }
            catch
            {
                // Giữ nguyên chuỗi kết nối cấu hình nếu không tự dò được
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
            IF OBJECT_ID(N'dbo.PhoneDetections', N'U') IS NULL
            BEGIN
                CREATE TABLE dbo.PhoneDetections (
                    DetectionId BIGINT IDENTITY(1,1) PRIMARY KEY,
                    StudentCode NVARCHAR(60) NULL,
                    SessionName NVARCHAR(120) NULL,
                    SourceType NVARCHAR(40) NOT NULL DEFAULT N'upload',
                    ImageName NVARCHAR(180) NULL,
                    PredictedLabel NVARCHAR(30) NOT NULL,
                    PredictedClass INT NOT NULL,
                    StatusLabel NVARCHAR(100) NOT NULL,
                    PhoneProbability FLOAT NOT NULL,
                    ConfidenceScore FLOAT NOT NULL,
                    Algorithm NVARCHAR(80) NOT NULL DEFAULT N'SVMClassifier',
                    FeatureDimension INT NOT NULL DEFAULT 2164,
                    ProcessingMs FLOAT NOT NULL DEFAULT 0,
                    DetectedAt DATETIME2 NOT NULL DEFAULT GETDATE(),
                    Note NVARCHAR(250) NULL,
                    CreatedAt DATETIME2 NOT NULL DEFAULT GETDATE()
                );
                CREATE INDEX IX_PhoneDetections_PredictedLabel ON dbo.PhoneDetections(PredictedLabel);
                CREATE INDEX IX_PhoneDetections_SourceType ON dbo.PhoneDetections(SourceType);
                CREATE INDEX IX_PhoneDetections_DetectedAt ON dbo.PhoneDetections(DetectedAt);
            END
            """;
        tableCmd.ExecuteNonQuery();
    }
}
