using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Mvc;

namespace OnlineProctor.Api.Controllers;

[ApiController]
[ApiExplorerSettings(IgnoreApi = true)]
[Route("python-api")]
public sealed class PythonApiProxyController : ControllerBase
{
    private readonly HttpClient _pythonApi;

    public PythonApiProxyController(IHttpClientFactory httpClientFactory)
    {
        _pythonApi = httpClientFactory.CreateClient("PythonApi");
    }

    [HttpGet("openapi.json")]
    public async Task<IActionResult> GetOpenApi(CancellationToken cancellationToken)
    {
        try
        {
            using var response = await _pythonApi.GetAsync("openapi.json", cancellationToken);
            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode);
            }

            var document = JsonNode.Parse(
                await response.Content.ReadAsStringAsync(cancellationToken));
            if (document is not JsonObject openApiObject)
            {
                return Problem(
                    title: "Python API returned an invalid OpenAPI document.",
                    statusCode: StatusCodes.Status502BadGateway);
            }

            openApiObject["servers"] = new JsonArray(
                new JsonObject { ["url"] = "/python-api" });

            return Content(openApiObject.ToJsonString(), "application/json");
        }
        catch (HttpRequestException exception)
        {
            return Problem(
                title: "Unable to load the Python API OpenAPI document.",
                detail: exception.Message,
                statusCode: StatusCodes.Status503ServiceUnavailable);
        }
    }

    [HttpGet("api/health")]
    public Task<IActionResult> GetHealth(CancellationToken cancellationToken) =>
        ForwardAsync(HttpMethod.Get, "api/health", cancellationToken);

    [HttpGet("api/dataset-status")]
    public Task<IActionResult> GetDatasetStatus(CancellationToken cancellationToken) =>
        ForwardAsync(HttpMethod.Get, "api/dataset-status", cancellationToken);

    [HttpGet("api/samples/{filename}/image")]
    public Task<IActionResult> GetSampleImage(string filename, CancellationToken cancellationToken) =>
        ForwardAsync(HttpMethod.Get, $"api/samples/{Uri.EscapeDataString(filename)}/image", cancellationToken);

    [HttpGet("api/model-info")]
    public Task<IActionResult> GetModelInfo(CancellationToken cancellationToken) =>
        ForwardAsync(HttpMethod.Get, "api/model-info", cancellationToken);

    [HttpGet("api/predictions")]
    public Task<IActionResult> GetPredictions(CancellationToken cancellationToken) =>
        ForwardAsync(HttpMethod.Get, "api/predictions", cancellationToken);

    [HttpPost("api/reload-model")]
    public Task<IActionResult> ReloadModel(CancellationToken cancellationToken) =>
        ForwardAsync(HttpMethod.Post, "api/reload-model", cancellationToken);

    [HttpPost("api/predict-sample/{sampleId}")]
    public Task<IActionResult> PredictSample(string sampleId, CancellationToken cancellationToken) =>
        ForwardAsync(HttpMethod.Post, $"api/predict-sample/{Uri.EscapeDataString(sampleId)}", cancellationToken);

    [HttpPost("api/predict-preview")]
    public Task<IActionResult> PredictPreview(CancellationToken cancellationToken) =>
        ForwardBodyAsync("api/predict-preview", cancellationToken);

    [HttpPost("api/predict-image")]
    public Task<IActionResult> PredictImage(CancellationToken cancellationToken) =>
        ForwardBodyAsync("api/predict-image", cancellationToken);

    [HttpPost("api/predict-batch")]
    public Task<IActionResult> PredictBatch(CancellationToken cancellationToken) =>
        ForwardBodyAsync("api/predict-batch", cancellationToken);

    private Task<IActionResult> ForwardBodyAsync(
        string path,
        CancellationToken cancellationToken)
    {
        var target = path + Request.QueryString;
        var request = new HttpRequestMessage(HttpMethod.Post, target)
        {
            Content = new StreamContent(Request.Body),
        };
        if (Request.ContentType is not null)
        {
            request.Content.Headers.TryAddWithoutValidation(
                "Content-Type",
                Request.ContentType);
        }

        return SendAsync(request, cancellationToken);
    }

    private Task<IActionResult> ForwardAsync(
        HttpMethod method,
        string path,
        CancellationToken cancellationToken)
    {
        var request = new HttpRequestMessage(
            method,
            path + Request.QueryString);
        return SendAsync(request, cancellationToken);
    }

    private async Task<IActionResult> SendAsync(
        HttpRequestMessage request,
        CancellationToken cancellationToken)
    {
        using (request)
        {
            try
            {
                using var response = await _pythonApi.SendAsync(
                    request,
                    HttpCompletionOption.ResponseHeadersRead,
                    cancellationToken);
                var body = await response.Content.ReadAsByteArrayAsync(cancellationToken);
                var contentType = response.Content.Headers.ContentType?.ToString()
                    ?? "application/octet-stream";

                Response.StatusCode = (int)response.StatusCode;
                return File(body, contentType);
            }
            catch (HttpRequestException exception)
            {
                return Problem(
                    title: "Unable to reach the Python AI service.",
                    detail: exception.Message,
                    statusCode: StatusCodes.Status503ServiceUnavailable);
            }
        }
    }
}
