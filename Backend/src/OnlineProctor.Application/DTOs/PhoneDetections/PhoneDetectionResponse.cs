namespace OnlineProctor.Application.DTOs.PhoneDetections;

public class PhoneDetectionResponse
{
    public long DetectionId { get; set; }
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
    public DateTime DetectedAt { get; set; }
    public string? Note { get; set; }
    public DateTime CreatedAt { get; set; }
}

public class PhoneDetectionStatsResponse
{
    public int TotalDetections { get; set; }
    public int PhoneDetectedCount { get; set; }
    public int NoPhoneCount { get; set; }
    public double ViolationRatePct { get; set; }
    public double AverageConfidence { get; set; }
    public double AverageProcessingMs { get; set; }
}
