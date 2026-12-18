"""Provider-independent AI layer.

Every agent depends on the `AIProvider` interface only, never on a concrete
vendor SDK. Providers are selected via AI_PROVIDER / credentials, and a fully
local MockProvider keeps the whole pipeline runnable (and honestly labelled)
without any paid API.
"""
