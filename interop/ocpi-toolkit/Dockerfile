# A small roaming network around https://github.com/IZIVIA/ocpi-toolkit (MIT), unchanged.
FROM gradle:8.14-jdk21 AS build
WORKDIR /app
COPY build.gradle.kts settings.gradle.kts ./
RUN gradle --no-daemon dependencies --configuration runtimeClasspath > /dev/null
COPY src src
RUN gradle --no-daemon installDist

FROM eclipse-temurin:21-jre-alpine
COPY --from=build /app/build/install/network /app
USER nobody
EXPOSE 8500
CMD ["/app/bin/network"]
