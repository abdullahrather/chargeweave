# https://github.com/solidstudiosh/ocpp-virtual-charge-point (Apache-2.0), unchanged. Their own
# Dockerfile leaves out cert/, which the program reads when a session is stopped.
FROM node:24-alpine
WORKDIR /app
ADD https://github.com/solidstudiosh/ocpp-virtual-charge-point.git#bbcd51087a1dd3e741172767843bd65adc4d2258 .
RUN npm ci
USER node
CMD ["sh", "-c", "exec npx tsx $ENTRY_POINT"]
