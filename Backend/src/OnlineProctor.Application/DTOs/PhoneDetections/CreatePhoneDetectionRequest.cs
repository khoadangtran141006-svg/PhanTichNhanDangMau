namespace OnlineProctor.Application.DTOs.PhoneDetections;

public class CreatePhoneDetectionRequest
{
    public string? StudentCode { get; set; }
    public string? SessionName { get; set; }
    public string SourceType { get; set; } = "upload";
    public string? ImageName { get; set; }
    public string PredictedLabel { get; set; } = "no_phone";
    public int PredictedClass { get; set; }
    public string StatusLabel { get; set; } = string.Empty;
    public double PhoneProbability { get; set; }
    public double ConfidenceScore { get; set; }
    public string Algorithm { get; set; } = "SVMClassifier";
    public int FeatureDimension { get; set; } = 2164;
    public double ProcessingMs { get; set; }
    public DateTime? DetectedAt { get; set; }
    public string? Note { get; set; }
}
