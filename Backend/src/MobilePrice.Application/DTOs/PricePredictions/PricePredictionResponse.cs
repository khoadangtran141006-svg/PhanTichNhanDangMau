namespace MobilePrice.Application.DTOs.PricePredictions;

public class PricePredictionResponse
{
    public long PredictionId { get; set; }
    public string Brand { get; set; } = string.Empty;
    public string? ModelName { get; set; }
    public string ProcessorBrand { get; set; } = string.Empty;
    public double RamGb { get; set; }
    public double StorageGb { get; set; }
    public int BatteryMah { get; set; }
    public double ScreenInches { get; set; }
    public double BackCamMp { get; set; }
    public double FrontCamMp { get; set; }
    public double WeightG { get; set; }
    public int LaunchedYear { get; set; }
    public double PredictedPriceUsd { get; set; }
    public double PredictedPriceVnd { get; set; }
    public double? MinPriceUsd { get; set; }
    public double? MaxPriceUsd { get; set; }
    public string SegmentCode { get; set; } = string.Empty;
    public string SegmentLabel { get; set; } = string.Empty;
    public string Algorithm { get; set; } = string.Empty;
    public double ConfidenceScore { get; set; }
    public DateTime PredictedAt { get; set; }
    public string? Note { get; set; }
    public DateTime CreatedAt { get; set; }
}

public class PricePredictionStatsResponse
{
    public int TotalPredictions { get; set; }
    public int TodayPredictions { get; set; }
    public double AveragePriceUsd { get; set; }
    public double AveragePriceVnd { get; set; }
    public double AverageConfidence { get; set; }
    public string? TopBrand { get; set; }
}
