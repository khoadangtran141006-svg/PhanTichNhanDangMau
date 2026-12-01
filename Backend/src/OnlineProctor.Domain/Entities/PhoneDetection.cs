namespace OnlineProctor.Domain.Entities;

public class PhoneDetection
{
    public long DetectionId { get; set; }
    public string? StudentCode { get; set; }
    public string? SessionName { get; set; }
    public string SourceType { get; set; } = "upload";
    public string? ImageName { get; set; }
    public string PredictedLabel { get; set; } = "no_phone";
    public int PredictedClass { get; set; }
    public string StatusLabel { get; set; } = "Không sử dụng điện thoại (Hợp lệ)";
    public double PhoneProbability { get; set; }
    public double ConfidenceScore { get; set; }
    public string Algorithm { get; set; } = "SVMClassifier";
    public int FeatureDimension { get; set; } = 2164;
    public double ProcessingMs { get; set; }
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    public string? Note { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}
