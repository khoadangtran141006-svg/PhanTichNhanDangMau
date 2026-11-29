using Microsoft.OpenApi.Models;
using MobilePrice.Application.Interfaces;
using MobilePrice.Application.Services;
using MobilePrice.Infrastructure.Data;
using MobilePrice.Infrastructure.Repositories;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(options =>
{
    options.SwaggerDoc("v1", new OpenApiInfo
    {
        Title = "MobilePrice Backend (.NET)",
        Version = "v1",
        Description = "API quản lý nhật ký, thống kê và tra cứu các lượt dự đoán giá điện thoại trong SQL Server."
    });
});
builder.Services.AddCors(options =>
{
    options.AddDefaultPolicy(policy =>
        policy.AllowAnyOrigin().AllowAnyMethod().AllowAnyHeader());
});
builder.Services.AddHttpClient("PythonApi", client =>
{
    var pythonApiUrl = builder.Configuration["PythonApi:BaseUrl"] ?? "http://127.0.0.1:5000";
    client.BaseAddress = new Uri(pythonApiUrl.TrimEnd('/') + "/");
    client.Timeout = TimeSpan.FromMinutes(3);
});

builder.Services.AddSingleton<DbConnectionFactory>();
builder.Services.AddScoped<IPricePredictionRepository, PricePredictionRepository>();
builder.Services.AddScoped<IPricePredictionService, PricePredictionService>();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI(options =>
{
    options.DocumentTitle = "MobilePrice ML — Swagger UI";
    options.SwaggerEndpoint("/swagger/v1/swagger.json", "MobilePrice Backend (.NET)");
    options.SwaggerEndpoint("/python-api/openapi.json", "MobilePrice Python AI Service");
});

if (!app.Environment.IsDevelopment())
{
    app.UseHttpsRedirection();
}

app.UseCors();
app.MapGet("/api/health", () => Results.Ok(new
{
    status = "ok",
    service = "MobilePrice.Api (.NET 10)",
    swagger = "/swagger"
}));
app.MapControllers();

app.Run();
