FROM node:22-bookworm-slim@sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e
WORKDIR /lab
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --ignore-scripts --no-audit --no-fund && mkdir /lab/work
COPY src/agentlab/worker.mjs src/agentlab/diagnostics.mjs src/agentlab/workshop.mjs src/agentlab/edits.mjs /lab/
USER 1000:1000
WORKDIR /lab/work
ENTRYPOINT ["node", "/lab/worker.mjs"]
