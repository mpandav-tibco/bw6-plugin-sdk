package @@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.runtime;

import java.io.Serializable;

/**
 * Payload class for a Java Global Instance shared resource.
 *
 * Create a Java Global Instance shared resource in Studio, point it at this
 * class and configure baseUrl / apiKey / timeout. Activities that declare
 * `resource:` receive the instance through `@Property`.
 */
public class ApiConnection implements Serializable {

    private static final long serialVersionUID = 1L;

    private String baseUrl;
    private String apiKey;
    private int timeout = 30000;

    public String getBaseUrl() {
        return baseUrl;
    }

    public void setBaseUrl(String baseUrl) {
        this.baseUrl = baseUrl;
    }

    public String getApiKey() {
        return apiKey;
    }

    public void setApiKey(String apiKey) {
        this.apiKey = apiKey;
    }

    public int getTimeout() {
        return timeout;
    }

    public void setTimeout(int timeout) {
        this.timeout = timeout;
    }

    @Override
    public String toString() {
        return "ApiConnection [baseUrl=" + baseUrl + ", timeout=" + timeout + "]";
    }
}
