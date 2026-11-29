/*
================================================================================
Controller: DemoController
Descriere: Orchestratorul REST din Phase 1 (Java 21 + Spring Boot 3).
Rol în proiect:
  - Expune API-ul `/api/demo/*` consumat de interfața Svelte 5 (port 5173).
  - Forwardează sincron imaginile și parametrii (epsilon, steps, models) către
    microserviciul Python (port 8000) folosind HTTP/1.1 multipart/form-data.
  - Expune lista dinamică de modele (`GET /api/demo/models`) și un health check.
================================================================================
*/
package ro.ddpa.controller;

import java.io.IOException;
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;
import org.springframework.web.multipart.MultipartFile;

import ro.ddpa.dto.PoisonResponse;

@RestController
@RequestMapping("/api/demo")
@CrossOrigin(origins = "*")
public class DemoController {

    private final RestClient restClient;

    public DemoController(@Value("${ai.worker.url}") String workerUrl) {
        // Folosim SimpleClientHttpRequestFactory (HTTP/1.1 standard) pentru a evita
        // headerul "Upgrade: h2c" (HTTP/2) pe care Uvicorn/FastAPI îl respinge.
        // Mărim ReadTimeout la 180s pentru a suporta ansambluri mari (6-11 modele pe CPU).
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofSeconds(10));
        factory.setReadTimeout(Duration.ofSeconds(180));

        this.restClient = RestClient.builder()
                .baseUrl(workerUrl)
                .requestFactory(factory)
                .build();
    }

    @PostMapping(value = "/protect", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public PoisonResponse protectImage(
            @RequestParam("file") MultipartFile file,
            @RequestParam(value = "epsilon", defaultValue = "0.05") double epsilon,
            @RequestParam(value = "steps", defaultValue = "10") int steps,
            @RequestParam(value = "models", defaultValue = "resnet50,mobilenet") String models
    ) throws IOException {

        // 1. Împachetăm octeții fișierului și garantăm un nume explicit (necesar pentru FastAPI UploadFile)
        ByteArrayResource fileResource = new ByteArrayResource(file.getBytes()) {
            @Override
            public String getFilename() {
                return (file.getOriginalFilename() != null && !file.getOriginalFilename().isBlank())
                        ? file.getOriginalFilename()
                        : "image.png";
            }
        };

        // 2. Setăm tipul MIME corect al imaginii (ex: image/png, image/jpeg)
        HttpHeaders fileHeaders = new HttpHeaders();
        fileHeaders.setContentType(file.getContentType() != null
                ? MediaType.parseMediaType(file.getContentType())
                : MediaType.IMAGE_PNG);
        HttpEntity<ByteArrayResource> fileEntity = new HttpEntity<>(fileResource, fileHeaders);

        // 3. Construim corpul multipart trimis către Python (valorile ca String pentru form-data)
        MultiValueMap<String, Object> body = new LinkedMultiValueMap<>();
        body.add("file", fileEntity);
        body.add("epsilon", String.valueOf(epsilon));
        body.add("steps", String.valueOf(steps));
        body.add("models", models);

        // 4. Apelăm Python pe portul 8000 prin HTTP/1.1 multipart/form-data
        return restClient.post()
                .uri("/poison")
                .contentType(MediaType.MULTIPART_FORM_DATA)
                .body(body)
                .retrieve()
                .body(PoisonResponse.class);
    }

    @GetMapping("/health")
    public String healthCheck() {
        try {
            restClient.get().uri("/").retrieve().body(String.class);
            return "✅ CONEXIUNE REUȘITĂ! Java (8080) comunică cu Python (8000).";
        } catch (Exception e) {
            return "⚠️ Eroare la contactarea Python: " + e.getMessage();
        }
    }

    // Proxy către Python (GET /models): livrează lista celor 11 modele către Svelte 5
    @GetMapping(value = "/models", produces = MediaType.APPLICATION_JSON_VALUE)
    public String getAvailableModels() {
        return restClient.get()
                .uri("/models")
                .retrieve()
                .body(String.class);
    }
}