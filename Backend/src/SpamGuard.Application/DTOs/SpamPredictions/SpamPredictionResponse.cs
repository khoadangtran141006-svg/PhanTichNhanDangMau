namespace SpamGuard.Application.DTOs.SpamPredictions;

public class SpamPredictionResponse
{
    public long PredictionId { get; set; }
    public string? Sender { get; set; }
    public string? Subject { get; set; }
    public string BodyPreview { get; set; } = string.Empty;
    public string PredictedLabel { get; set; } = "ham";
    public int PredictedClass { get; set; }
    public double SpamProbability { get; set; }
    public double ConfidenceScore { get; set; }
    public string RiskCode { get; set; } = "SafeHam";
    public string RiskLabel { get; set; } = string.Empty;
    public string Algorithm { get; set; } = "SVM";
    public double ProcessingMs { get; set; }
    public DateTime PredictedAt { get; set; }
    public string? Note { get; set; }
    public DateTime CreatedAt { get; set; }
}

public class SpamPredictionStatsResponse
{
    public int TotalPredictions { get; set; }
    public int SpamCount { get; set; }
    public int HamCount { get; set; }
    public double SpamRatePct { get; set; }
    public double AverageConfidence { get; set; }
}
