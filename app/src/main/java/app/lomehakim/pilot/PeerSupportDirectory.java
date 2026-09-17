package app.lomehakim.pilot;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/**
 * Human / peer-support providers are deliberately modeled separately from private
 * Ramzor contacts and official emergency services. Every direct endpoint is
 * fail-closed unless independently verified for the current provider state.
 */
final class PeerSupportDirectory {
    static final class Provider {
        final String id;
        final String name;
        final String description;
        final String serviceUrl;
        final boolean published24x7;
        final boolean bestEffortNoAvailabilityGuarantee;
        final boolean peerVolunteers;
        final boolean whatsappRoutingPublished;
        final boolean locationMatchingPublished;
        final String directPhone;
        final String directWhatsapp;
        final String videoUrl;

        Provider(
                String id,
                String name,
                String description,
                String serviceUrl,
                boolean published24x7,
                boolean bestEffortNoAvailabilityGuarantee,
                boolean peerVolunteers,
                boolean whatsappRoutingPublished,
                boolean locationMatchingPublished,
                String directPhone,
                String directWhatsapp,
                String videoUrl) {
            this.id = id;
            this.name = name;
            this.description = description;
            this.serviceUrl = serviceUrl;
            this.published24x7 = published24x7;
            this.bestEffortNoAvailabilityGuarantee = bestEffortNoAvailabilityGuarantee;
            this.peerVolunteers = peerVolunteers;
            this.whatsappRoutingPublished = whatsappRoutingPublished;
            this.locationMatchingPublished = locationMatchingPublished;
            this.directPhone = directPhone == null ? "" : directPhone;
            this.directWhatsapp = directWhatsapp == null ? "" : directWhatsapp;
            this.videoUrl = videoUrl == null ? "" : videoUrl;
        }

        boolean hasVerifiedDirectPhone() {
            return !directPhone.isEmpty();
        }

        boolean hasVerifiedDirectWhatsapp() {
            return !directWhatsapp.isEmpty();
        }

        boolean hasVerifiedVideo() {
            return !videoUrl.isEmpty();
        }
    }

    private static final Provider HALOMBULANCE = new Provider(
            "halombulance",
            "הלום בולנס",
            "תמיכה רגשית ראשונית מאנשים שמבינים את החוויה מבפנים.",
            "https://halombulance.com/halom-bulance",
            true,   // Provider currently publishes the service as 24/7.
            true,   // Provider terms also say service is best-effort with no response-time guarantee.
            true,
            true,
            true,
            "",   // Promotional phone exists, but was not independently verified in official sources.
            "",   // WhatsApp routing is published; a current direct wa.me endpoint was not verified.
            ""    // No verified video endpoint found in this research pass.
    );

    private PeerSupportDirectory() { }

    static List<Provider> verifiedProviders() {
        return Collections.unmodifiableList(Arrays.asList(HALOMBULANCE));
    }

    static Provider primary() {
        return HALOMBULANCE;
    }
}
