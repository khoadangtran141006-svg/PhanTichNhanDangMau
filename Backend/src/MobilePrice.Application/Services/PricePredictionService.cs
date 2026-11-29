using MobilePrice.Application.DTOs.PricePredictions;
using MobilePrice.Application.Interfaces;
using MobilePrice.Domain.Entities;

namespace MobilePrice.Application.Services;

public class PricePredictionService : IPricePredictionService
{
    private const double UsdToVndRate = 25500.0;
    private readonly IPricePredictionRepository _repository;

    public PricePredictionService(IPricePredictionRepository repository)
    {
        _repository = repository;
    }

    public async Task<IReadOnlyList<PricePredictionResponse>> GetAllAsync(string? search = null, string? segment = null)
    {
        var items = await _repository.GetAllAsync(search, segment);
        return items.Select(MapToResponse).ToList();
    }

    public async Task<PricePredictionResponse?> GetByIdAsync(long id)
    {
        var item = await _repository.GetByIdAsync(id);
        return item == null ? null : MapToResponse(item);
    }

    public async Task<PricePredictionResponse> CreateAsync(CreatePricePredictionRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.Brand))
            throw new ArgumentException("Hãng sản xuất (Brand) không được để trống.");
        if (string.IsNullOrWhiteSpace(request.ProcessorBrand))
            throw new ArgumentException("Dòng vi xử lý (ProcessorBrand) không được để trống.");
        if (request.RamGb <= 0)
            throw new ArgumentException("Dung lượng RAM phải lớn hơn 0 GB.");
        if (request.StorageGb <= 0)
            throw new ArgumentException("Bộ nhớ trong phải lớn hơn 0 GB.");
        if (request.PredictedPriceUsd <= 0)
            throw new ArgumentException("Giá dự đoán (USD) phải lớn hơn 0.");

        var (defaultSegCode, defaultSegLabel) = ResolveSegment(request.PredictedPriceUsd);
        var priceVnd = request.PredictedPriceVnd is > 0
            ? request.PredictedPriceVnd.Value
            : Math.Round(request.PredictedPriceUsd * UsdToVndRate / 1000.0) * 1000.0;

        var entity = new PricePrediction
        {
            Brand = request.Brand.Trim(),
            ModelName = string.IsNullOrWhiteSpace(request.ModelName) ? null : request.ModelName.Trim(),
            ProcessorBrand = request.ProcessorBrand.Trim(),
            RamGb = request.RamGb,
            StorageGb = request.StorageGb,
            BatteryMah = request.BatteryMah > 0 ? request.BatteryMah : 5000,
            ScreenInches = request.ScreenInches > 0 ? request.ScreenInches : 6.5,
            BackCamMp = request.BackCamMp >= 0 ? request.BackCamMp : 50,
            FrontCamMp = request.FrontCamMp >= 0 ? request.FrontCamMp : 12,
            WeightG = request.WeightG > 0 ? request.WeightG : 190,
            LaunchedYear = request.LaunchedYear >= 2015 ? request.LaunchedYear : 2025,
            PredictedPriceUsd = Math.Round(request.PredictedPriceUsd, 2),
            PredictedPriceVnd = priceVnd,
            MinPriceUsd = request.MinPriceUsd.HasValue ? Math.Round(request.MinPriceUsd.Value, 2) : null,
            MaxPriceUsd = request.MaxPriceUsd.HasValue ? Math.Round(request.MaxPriceUsd.Value, 2) : null,
            SegmentCode = string.IsNullOrWhiteSpace(request.SegmentCode) ? defaultSegCode : request.SegmentCode.Trim(),
            SegmentLabel = string.IsNullOrWhiteSpace(request.SegmentLabel) ? defaultSegLabel : request.SegmentLabel.Trim(),
            Algorithm = string.IsNullOrWhiteSpace(request.Algorithm) ? "RandomForestRegressor" : request.Algorithm.Trim(),
            ConfidenceScore = request.ConfidenceScore is >= 0 and <= 1 ? request.ConfidenceScore.Value : 0.91,
            PredictedAt = request.PredictedAt ?? DateTime.Now,
            Note = string.IsNullOrWhiteSpace(request.Note) ? null : request.Note.Trim(),
            CreatedAt = DateTime.Now
        };

        var newId = await _repository.CreateAsync(entity);
        entity.PredictionId = newId;
        return MapToResponse(entity);
    }

    public Task<bool> DeleteAsync(long id) => _repository.DeleteAsync(id);

    public async Task<PricePredictionStatsResponse> GetStatsAsync()
    {
        var all = await _repository.GetAllAsync();
        var today = DateTime.Today;
        var total = all.Count;
        var todayCount = all.Count(x => x.PredictedAt.Date == today);
        var avgUsd = total > 0 ? all.Average(x => x.PredictedPriceUsd) : 0.0;
        var avgVnd = total > 0 ? all.Average(x => x.PredictedPriceVnd) : 0.0;
        var avgConf = total > 0 ? all.Average(x => x.ConfidenceScore) : 0.0;
        var topBrand = total > 0
            ? all.GroupBy(x => x.Brand, StringComparer.OrdinalIgnoreCase)
                 .OrderByDescending(g => g.Count())
                 .First()
                 .Key
            : null;

        return new PricePredictionStatsResponse
        {
            TotalPredictions = total,
            TodayPredictions = todayCount,
            AveragePriceUsd = Math.Round(avgUsd, 2),
            AveragePriceVnd = Math.Round(avgVnd, 0),
            AverageConfidence = Math.Round(avgConf, 4),
            TopBrand = topBrand
        };
    }

    private static (string Code, string Label) ResolveSegment(double priceUsd)
    {
        if (priceUsd < 250) return ("Budget", "Giá rẻ");
        if (priceUsd < 500) return ("MidRange", "Tầm trung");
        if (priceUsd < 800) return ("UpperMid", "Cận cao cấp");
        return ("Flagship", "Flagship");
    }

    private static PricePredictionResponse MapToResponse(PricePrediction x) => new()
    {
        PredictionId = x.PredictionId,
        Brand = x.Brand,
        ModelName = x.ModelName,
        ProcessorBrand = x.ProcessorBrand,
        RamGb = x.RamGb,
        StorageGb = x.StorageGb,
        BatteryMah = x.BatteryMah,
        ScreenInches = x.ScreenInches,
        BackCamMp = x.BackCamMp,
        FrontCamMp = x.FrontCamMp,
        WeightG = x.WeightG,
        LaunchedYear = x.LaunchedYear,
        PredictedPriceUsd = x.PredictedPriceUsd,
        PredictedPriceVnd = x.PredictedPriceVnd,
        MinPriceUsd = x.MinPriceUsd,
        MaxPriceUsd = x.MaxPriceUsd,
        SegmentCode = x.SegmentCode,
        SegmentLabel = x.SegmentLabel,
        Algorithm = x.Algorithm,
        ConfidenceScore = x.ConfidenceScore,
        PredictedAt = x.PredictedAt,
        Note = x.Note,
        CreatedAt = x.CreatedAt
    };
}
