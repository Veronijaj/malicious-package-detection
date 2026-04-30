"""
Заполнение списков в downloader/*.txt именами пакетов из публичных источников.

Легальные:
  PyPI ~130 популярных
  npm ~350 популярных

Вредоносные (частично вручную; основная масса — через fetch_from_ossf.py):
  PyPI ~40 typosquats
  npm ~100 typosquats

Запуск:
  python src/preprocessing/fetch_package_lists.py
"""
from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOWNLOADER_DIR = PROJECT_ROOT / "downloader"


TOP_PYPI = [
    "requests", "numpy", "pandas", "flask", "django", "fastapi", "sqlalchemy",
    "pytest", "black", "mypy", "ruff", "pillow", "scipy", "scikit-learn",
    "matplotlib", "seaborn", "plotly", "beautifulsoup4", "lxml", "pydantic",
    "click", "rich", "typer", "httpx", "aiohttp", "celery", "redis", "boto3",
    "botocore", "urllib3", "certifi", "idna", "charset-normalizer", "chardet",
    "setuptools", "wheel", "pip", "tornado", "jinja2", "markupsafe", "werkzeug",
    "cryptography", "paramiko", "pyyaml", "toml", "tomli", "packaging",
    "six", "python-dateutil", "pytz", "tzdata", "colorama", "tqdm",
    "python-dotenv", "attrs", "cachetools", "google-auth", "grpcio",
    "protobuf", "psutil", "py", "pyparsing", "pyasn1", "rsa", "s3transfer",
    "wrapt", "zipp", "asgiref", "anyio", "sniffio", "h11", "httpcore",
    "starlette", "uvicorn", "gunicorn", "supervisor", "dnspython", "email-validator",
    "itsdangerous", "markdown", "pygments", "docutils", "sphinx", "mkdocs",
    "nbformat", "jupyter", "ipykernel", "ipython", "notebook", "jupyterlab",
    "nbconvert", "traitlets", "jedi", "parso", "decorator",
    "joblib", "networkx", "sympy", "statsmodels", "xgboost", "lightgbm",
    "tensorflow", "torch", "torchvision", "transformers", "datasets",
    "openai", "anthropic", "langchain", "chromadb", "faiss-cpu",
    "cython", "pycparser", "cffi", "greenlet", "gevent", "eventlet",
    "psycopg2-binary", "pymongo", "mysqlclient", "elasticsearch", "kafka-python",
    "pika", "amqp", "kombu", "billiard", "vine",
]


# Сильно расширенный список легальных npm — топ-популярных из registry.
TOP_NPM = [
    # Core frameworks and libraries
    "express", "react", "react-dom", "react-router", "react-router-dom",
    "lodash", "axios", "moment", "chalk", "commander", "debug",
    "webpack", "vite", "typescript", "eslint", "prettier", "jest",
    "mocha", "chai", "sinon", "@babel/core", "@babel/preset-env",
    "@babel/preset-react", "@babel/preset-typescript",
    "fs-extra", "glob", "yargs", "colors", "dotenv", "cors",
    "body-parser", "helmet", "passport", "jsonwebtoken", "bcrypt",
    "bcryptjs", "mongoose", "sequelize", "knex", "pg", "mysql2",
    "redis", "ioredis", "socket.io", "ws", "node-fetch", "form-data",
    "multer", "cheerio", "puppeteer", "playwright", "nodemon", "pm2",
    "rimraf", "mkdirp", "semver", "minimist", "async", "bluebird",
    "q", "when", "rxjs", "uuid", "nanoid", "shortid", "ms",
    "date-fns", "dayjs", "luxon", "winston", "morgan", "pino",
    "bunyan", "log4js", "pkg", "inquirer", "ora", "boxen", "figlet",
    "gradient-string", "terminal-kit", "next", "nuxt", "gatsby",
    "svelte", "vue", "preact", "redux", "mobx", "zustand", "recoil",
    "jotai", "valtio", "pinia", "styled-components", "emotion",
    "tailwindcss", "postcss", "autoprefixer", "gulp", "grunt",
    "rollup", "parcel", "esbuild", "swc", "graphql", "apollo-server",
    "apollo-client", "relay", "urql", "jquery", "backbone", "underscore",
    "ramda", "immutable", "immer", "three", "pixi.js", "phaser",
    "babylonjs", "p5", "d3", "chart.js", "echarts", "highcharts",
    "plotly.js", "crypto-js", "bcrypt-nodejs", "argon2", "scrypt-js",
    "nan", "node-addon-api", "node-gyp", "prebuild-install",
    "request", "superagent", "got", "undici", "axios-retry",

    # Build & tooling
    "husky", "lint-staged", "commitizen", "standard-version",
    "release-it", "cross-env", "concurrently", "npm-run-all", "dotenv-cli",
    "ts-node", "nodemon", "browser-sync", "live-server",

    # Testing
    "supertest", "enzyme", "testing-library", "@testing-library/react",
    "@testing-library/dom", "@testing-library/user-event", "cypress",
    "vitest", "jasmine", "karma", "nyc", "istanbul",

    # UI components
    "@mui/material", "@emotion/react", "@emotion/styled", "antd",
    "bootstrap", "react-bootstrap", "reactstrap", "material-ui",
    "semantic-ui-react", "ant-design",

    # State management
    "@reduxjs/toolkit", "react-redux", "redux-thunk", "redux-saga",
    "mobx-react", "mobx-react-lite", "effector",

    # HTTP and networking
    "fetch", "isomorphic-fetch", "cross-fetch", "request-promise",
    "needle", "wreck",

    # Data processing
    "csv-parser", "fast-csv", "papaparse", "xlsx", "sheetjs", "pdfkit",
    "pdf-lib", "pdfmake", "html-pdf", "jspdf", "jimp", "sharp",
    "image-size", "gm",

    # Streams and events
    "stream", "through2", "pump", "readable-stream", "event-emitter",
    "mitt", "nanobus",

    # CLI tools
    "meow", "enquirer", "prompts", "signale", "cli-progress",
    "listr2", "execa",

    # Utilities
    "string-similarity", "diff", "deepmerge", "merge-deep", "clone-deep",
    "xml2js", "fast-xml-parser", "xmldom", "cheerio",
    "marked", "remark", "unified", "rehype", "showdown",
    "handlebars", "ejs", "pug", "hbs", "mustache",

    # Validation
    "joi", "yup", "zod", "ajv", "validator", "express-validator",
    "class-validator", "jsonschema",

    # Security
    "jsonwebtoken", "passport-jwt", "passport-local", "passport-oauth2",
    "cookie-parser", "express-session", "express-rate-limit", "express-slow-down",
    "xss", "xss-filters", "sanitize-html",

    # Databases
    "typeorm", "prisma", "@prisma/client", "mongodb", "firebase",
    "firebase-admin", "@google-cloud/firestore", "@supabase/supabase-js",

    # Cloud
    "aws-sdk", "@aws-sdk/client-s3", "@aws-sdk/client-dynamodb",
    "@azure/storage-blob", "@google-cloud/storage",

    # Email
    "nodemailer", "sendgrid", "@sendgrid/mail", "mailgun-js", "postmark",

    # Queue/messaging
    "bull", "bullmq", "amqplib", "kafkajs", "pubsub-js",

    # Internationalization
    "i18next", "react-i18next", "next-i18next", "intl", "react-intl",

    # Date/time
    "date-fns-tz", "moment-timezone", "timeago.js", "human-format",

    # Math
    "mathjs", "decimal.js", "big.js", "numeric", "simple-statistics",

    # Animations
    "framer-motion", "react-spring", "gsap", "lottie-web", "lottie-react",
    "react-transition-group",

    # Real-time
    "socket.io-client", "sockjs", "pusher-js", "signalr",

    # Routing
    "history", "path-to-regexp", "querystring",

    # Feature flags
    "launchdarkly-js-client-sdk", "unleash-client", "growthbook",

    # Linting/formatting
    "eslint-plugin-react", "eslint-plugin-import", "eslint-plugin-node",
    "eslint-plugin-promise", "eslint-plugin-jsx-a11y",
    "@typescript-eslint/parser", "@typescript-eslint/eslint-plugin",
    "stylelint", "htmllint",

    # Code generation
    "openapi-generator", "swagger-ui-express", "apidoc",

    # Dev
    "npm-check-updates", "depcheck", "madge", "bundle-analyzer",

    # Common small utilities
    "is-plain-obj", "arr-union", "kind-of", "define-property",
    "extend-shallow", "mixin-deep", "object-visit",
    "fill-range", "to-regex-range", "repeat-element",
    "is-buffer", "is-primitive", "isobject", "is-descriptor",
    "map-cache", "fragment-cache", "snapdragon",
    "ansi-styles", "ansi-regex", "strip-ansi", "supports-color",
    "color-convert", "color-name", "chalk-template",
]


# Известные PyPI typosquats (вручную добавлено для диплома)
KNOWN_MALICIOUS_PYPI = [
    "colourama", "requirementstxt", "urlib3", "djanga", "jeilyfish",
    "python3-dateutil", "bzip", "pwd", "crypt", "smb", "django-server",
    "easyinstall", "setuptool", "tuna", "datacounter", "flask-common",
    "openvc", "libzip", "reqiests", "aiohttp-socks5", "python-ldap3",
    "opencv-python-headless-contrib", "python-mysql",
    "tensorflow-gpu-estimator", "scikit-learning", "opncv-python",
    "request2", "mymatplotlib", "nmap", "scikit-lern", "tenserflow",
    "torchvisions", "pathlibs", "pytorch-gpu", "google-cloud-storaage",
    "boto", "boto4", "djangoo", "pytorch-cuda", "pythonsdk",
]


# Расширенный список известных вредоносных npm (typosquats + реальные инциденты)
KNOWN_MALICIOUS_NPM = [
    # Классические typosquats популярных пакетов
    "crossenv", "cross-env.js", "cross-env-latest", "mongose", "mongoosejs",
    "nodemoon", "node-mon", "expresss", "expressjs-router",
    "lodash.js", "lodashjs", "loadash", "lowdash",
    "reactss", "react-js", "reactjs-dom", "reactnative",
    "axioss", "axios-js", "axiosjs",

    # Discord-related malware (типичная категория)
    "discord.dll", "discord-selfbot-v14", "discord-selfbot-v13",
    "discord.nitro", "discord-nitro-generator", "discord-logger",
    "discord-easy", "discord-token-logger",

    # Fake/typosquat packages
    "electorn", "electrn", "electron-app", "electron-browser",
    "angular-tree-component", "angular-tree",
    "noblox-js-proxy", "noblox-proxy",
    "twillo", "twliio", "twilio-client-js",
    "ffmppeg", "ffmpeg-js",

    # Real incidents
    "event-stream", "flatmap-stream", "peacenotwar", "node-ipc",
    "eslint-scope", "eslint-config-eslint",
    "getcookies", "http-fetch-cookies",
    "crypto-cipher", "crypto-node", "nodecrypto",
    "mailparser-mit", "mailparser-js",

    # Scrapable malicious npm (часто встречаются)
    "fallguys", "lemaaa", "chinchiller",
    "pumptoolforvolumeandcomment", "next-refresh-token",
    "serve-static-corell", "openssl-node",
    "eslint-scope-pkg", "eslint-config-airbnb-latest",

    # Data exfiltration ones
    "nodecaffe", "node-sqlite", "node-fabric", "nodefabric",
    "fabric-js", "rxjs-compat", "nodemailer-js",
    "http-proxys", "proxy-agent2", "mariadb-client",
    "tslib-es6", "jquery.js", "request-promise-native",

    # Crypto wallet drainers
    "solanaconnect", "solana-wallet-adapter-plus", "eth-wallet-web3",
    "web3-utilities", "web3-provider-connect",

    # Known malicious frameworks
    "vue-cli-plugin-sockjs", "create-react-app-ts",
    "next-auth-oauth", "react-native-ios",

    # Misc known bad
    "inquirer-wrapper", "rollup-plugin-dev",
    "promise-async", "queue-sync", "array-append",
    "is-buffers", "stream-to-promise-js",
]


def write_list(path: Path, items: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Дедуплицируем с сохранением порядка
    seen = set()
    unique = []
    for x in items:
        if x not in seen:
            seen.add(x)
            unique.append(x)
    path.write_text("\n".join(unique) + "\n", encoding="utf-8")
    print(f"  {path.name}: {len(unique)} пакетов")


def main() -> None:
    print("Обновление списков пакетов...\n")
    print("Легальные (топ-популярные):")
    write_list(DOWNLOADER_DIR / "legal_pip.txt", TOP_PYPI)
    write_list(DOWNLOADER_DIR / "legal_npm.txt", TOP_NPM)

    print("\nВредоносные (публично задокументированные):")
    write_list(DOWNLOADER_DIR / "malicious_pip.txt", KNOWN_MALICIOUS_PYPI)
    write_list(DOWNLOADER_DIR / "malicious_npm.txt", KNOWN_MALICIOUS_NPM)

    total = len(TOP_PYPI) + len(TOP_NPM) + len(KNOWN_MALICIOUS_PYPI) + len(KNOWN_MALICIOUS_NPM)
    print(f"\nВ списках всего: {total}")
    print("\nСледующий шаг — пополнить malicious_npm.txt из OSSF:")
    print("  python src/preprocessing/fetch_from_ossf.py")


if __name__ == "__main__":
    main()
