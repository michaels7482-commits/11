FROM ghcr.io/cirruslabs/android-sdk:36

USER root

ARG GRADLE_VERSION=8.13
ARG GRADLE_SHA256=20f1b1176237254a6fc204d8434196fa11a4cfb387567519c61556e8710aed78

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl unzip python3 \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL --retry 3 --retry-all-errors \
      "https://services.gradle.org/distributions/gradle-${GRADLE_VERSION}-bin.zip" \
      -o /tmp/gradle.zip \
    && printf '%s  %s\n' "${GRADLE_SHA256}" /tmp/gradle.zip | sha256sum -c - \
    && unzip -q /tmp/gradle.zip -d /opt \
    && rm -f /tmp/gradle.zip

ENV PATH="/opt/gradle-${GRADLE_VERSION}/bin:${PATH}"

WORKDIR /workspace
COPY . /workspace/

RUN gradle :app:assembleDebug --no-daemon --stacktrace

RUN test -s /workspace/app/build/outputs/apk/debug/app-debug.apk \
    && "${ANDROID_HOME}/build-tools/36.0.0/aapt2" dump badging /workspace/app/build/outputs/apk/debug/app-debug.apk > /workspace/P5_PROBE_BADGING.txt \
    && grep -F "package: name='app.lomehakim.p5probe'" /workspace/P5_PROBE_BADGING.txt \
    && grep -F "instrumentation: name='app.lomehakim.p5probe.P5ProbeInstrumentation'" /workspace/P5_PROBE_BADGING.txt \
    && grep -F "targetPackage='app.lomehakim.sos'" /workspace/P5_PROBE_BADGING.txt \
    && sha256sum /workspace/app/build/outputs/apk/debug/app-debug.apk > /workspace/P5_PROBE_SHA256.txt \
    && cp /workspace/app/build/outputs/apk/debug/app-debug.apk /workspace/SOS_P5_PROBE.apk

CMD ["/bin/sh","-lc","exec python3 -m http.server \"${PORT:-8080}\" --bind 0.0.0.0 --directory /workspace"]
