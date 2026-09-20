FROM cometa/emulator:Android_15.0_API35_x86_64
USER root
WORKDIR /work
COPY . /work
ENTRYPOINT ["/bin/bash", "/work/ci/p5_railway_api35_runtime.sh"]
