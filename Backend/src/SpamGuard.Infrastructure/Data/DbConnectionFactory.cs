
using Microsoft.Extensions.Configuration;
using Npgsql;
using System.Data;

namespace SpamGuard.Infrastructure.Data;

public class DbConnectionFactory
{
    private readonly string _connectionString;

    public DbConnectionFactory(IConfiguration configuration)
    {
        _connectionString =
            configuration.GetConnectionString("DefaultConnection")
            ?? throw new InvalidOperationException(
                "Không tìm thấy ConnectionStrings:DefaultConnection. " +
                "Vui lòng cấu hình biến môi trường ConnectionStrings__DefaultConnection."
            );

        if (string.IsNullOrWhiteSpace(_connectionString))
        {
            throw new InvalidOperationException(
                "Connection string PostgreSQL không được để trống."
            );
        }
    }

    public IDbConnection CreateConnection()
    {
        return new NpgsqlConnection(_connectionString);
    }
}
