
# Stage 1: Build application
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build

WORKDIR /src

# Copy project files
COPY ["src/SpamGuard.Api/SpamGuard.Api.csproj", "src/SpamGuard.Api/"]
COPY ["src/SpamGuard.Application/SpamGuard.Application.csproj", "src/SpamGuard.Application/"]
COPY ["src/SpamGuard.Domain/SpamGuard.Domain.csproj", "src/SpamGuard.Domain/"]
COPY ["src/SpamGuard.Infrastructure/SpamGuard.Infrastructure.csproj", "src/SpamGuard.Infrastructure/"]

# Restore dependencies
RUN dotnet restore "src/SpamGuard.Api/SpamGuard.Api.csproj"

# Copy source code
COPY . .

# Publish application
WORKDIR /src/src/SpamGuard.Api

RUN dotnet publish "SpamGuard.Api.csproj" \
    -c Release \
    -o /app/publish \
    /p:UseAppHost=false

# Stage 2: Run application
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS final

WORKDIR /app

COPY --from=build /app/publish .

# Render default web service port
ENV ASPNETCORE_HTTP_PORTS=10000

EXPOSE 10000

ENTRYPOINT ["dotnet", "SpamGuard.Api.dll"]
