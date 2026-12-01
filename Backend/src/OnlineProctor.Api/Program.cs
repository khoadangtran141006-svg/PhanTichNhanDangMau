using OnlineProctor.Application.Interfaces;
using OnlineProctor.Application.Services;
using OnlineProctor.Infrastructure.Data;
using OnlineProctor.Infrastructure.Repositories;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();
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
builder.Services.AddScoped<IPhoneDetectionRepository, PhoneDetectionRepository>();
builder.Services.AddScoped<IPhoneDetectionService, PhoneDetectionService>();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI(options =>
{
    options.DocumentTitle = "OnlineProctor ML — Swagger UI Kép (.NET 10 + Python AI)";
    options.SwaggerEndpoint("/swagger/v1/swagger.json", "OnlineProctor Backend (.NET 10)");
    options.SwaggerEndpoint("/python-api/openapi.json", "OnlineProctor Python AI Service");
});

if (!app.Environment.IsDevelopment())
{
    app.UseHttpsRedirection();
}

app.UseCors();
app.MapGet("/api/health", () => Results.Ok(new
{
    status = "ok",
    service = "OnlineProctor.Api (.NET 10)",
    swagger = "/swagger"
}));
app.MapControllers();

app.Run();
