/*
================================================================================
DTO: PoisonResponse (Java 21 Record)
Descriere: Obiect imutabil de transfer de date (Data Transfer Object) care
           mapează exact răspunsul JSON returnat de worker-ul Python (POST /poison)
           și îl livrează către frontend-ul Svelte 5.
Rol în proiect:
  - Elimină codul boilerplate (constructor, getters, equals, hashCode, toString).
  - Transportă atât rezultatele atacului (etichete, confidențe, imagine Base64),
    cât și metadatele experimentale (models_used, elapsed_seconds) necesare
    pentru etichetarea automată White-Box vs. True Black-Box în UI.
================================================================================
*/
package ro.ddpa.dto;

import java.util.List;

public record PoisonResponse(
    String original_label,          // Clasa prezisă inițial pe imaginea curată
    double original_confidence,     // Confidența (%) inițială
    String poisoned_label,          // Clasa falsă prezisă după atacul PGD
    double poisoned_confidence,     // Confidența (%) pe clasa falsă
    double epsilon,                 // Bugetul maxim de zgomot (bila L_infinit)
    int steps,                      // Numărul de iterații PGD executate
    List<String> models_used,       // Lista ID-urilor modelelor folosite la atac (White-Box)
    double elapsed_seconds,         // Timpul total de execuție al atacului (secunde)
    String poisoned_image_base64    // Imaginea otrăvită codificată Base64 PNG
) {}