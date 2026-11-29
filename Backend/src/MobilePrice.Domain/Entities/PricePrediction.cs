namespace MobilePrice.Domain.Entities;

public class PricePrediction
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
    public string SegmentCode { get; set; } = "MidRange";
    public string SegmentLabel { get; set; } = "Tầm trung";
    public string Algorithm { get; set; } = "RandomForestRegressor";
    public double ConfidenceScore { get; set; } = 0.90;
    public DateTime PredictedAt { get; set; } = DateTime.Now;
    public string? Note { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.Now;
}
