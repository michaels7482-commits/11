FROM saschpe/android-emulator:35-jdk17.0.14_7

USER root
ARG GRADLE_VERSION=8.13
ARG GRADLE_SHA256=20f1b1176237254a6fc204d8434196fa11a4cfb387567519c61556e8710aed78

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 ca-certificates curl unzip \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL --retry 3 --retry-all-errors \
      "https://services.gradle.org/distributions/gradle-${GRADLE_VERSION}-bin.zip" \
      -o /tmp/gradle.zip \
    && printf '%s  %s\n' "${GRADLE_SHA256}" /tmp/gradle.zip | sha256sum -c - \
    && unzip -q /tmp/gradle.zip -d /opt \
    && rm -f /tmp/gradle.zip \
    && chown -R nonroot:nonroot /opt/gradle-${GRADLE_VERSION} /opt/android-sdk-linux

ENV PATH="/opt/gradle-${GRADLE_VERSION}/bin:${PATH}"

USER nonroot
RUN sdkmanager --install "system-images;android-35;google_apis;x86_64" \
    && mkdir -p /home/nonroot/.android \
    && echo no | avdmanager create avd --force -n sos_p5_api35 -k "system-images;android-35;google_apis;x86_64"

WORKDIR /workspace
COPY --chown=nonroot:nonroot . /workspace/

RUN gradle :app:assembleDebug --no-daemon --stacktrace \
    && test -s /workspace/app/build/outputs/apk/debug/app-debug.apk \
    && cp /workspace/app/build/outputs/apk/debug/app-debug.apk /workspace/SOS_P5_PROBE.apk \
    && chmod +x /workspace/run_p5_runtime.sh /workspace/ci/*.sh /workspace/tools/*.py

EXPOSE 8080
CMD ["/bin/bash","/workspace/run_p5_runtime.sh"]
