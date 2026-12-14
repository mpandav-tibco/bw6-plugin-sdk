package com.tibco.bw.palette.graphql.palette.graphql.runtime;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * A small strict JSON reader and writer (RFC 8259) with no dependencies.
 *
 * <p>The connector must hand the {@code data}, {@code errors} and {@code extensions} parts of a
 * response to the process exactly as the server sent them, so {@link #rawMembers(String)} returns the
 * untouched text of each top-level member. {@link #parse(String)} builds a tree for the places that need
 * to look inside a value (error messages, header maps).
 */
final class GraphQLJson {

    private GraphQLJson() {
    }

    /** A JSON syntax problem, with the character offset. */
    static final class JsonException extends IllegalArgumentException {
        private static final long serialVersionUID = 1L;

        JsonException(final String message, final int offset) {
            super(message + " at offset " + offset);
        }
    }

    /** Parses {@code text} into Map (object), List (array), String, Long, Double, Boolean or null. */
    static Object parse(final String text) {
        final Reader r = new Reader(text);
        r.skipWs();
        final Object value = r.readValue();
        r.skipWs();
        r.expectEnd();
        return value;
    }

    /** True when {@code text} is one syntactically valid JSON value. */
    static boolean isValid(final String text) {
        try {
            parse(text);
            return true;
        } catch (JsonException e) {
            return false;
        }
    }

    /**
     * The raw text of every member of the top-level object, in order. Nested values are not
     * interpreted, so a key called "data" inside an error never gets mistaken for the response's data.
     *
     * @throws JsonException when {@code text} is not a JSON object
     */
    static Map<String, String> rawMembers(final String text) {
        final Reader r = new Reader(text);
        r.skipWs();
        final Map<String, String> members = new LinkedHashMap<String, String>();
        r.expect('{');
        r.skipWs();
        if (r.peek() == '}') {
            r.pos++;
        } else {
            while (true) {
                r.skipWs();
                final String key = r.readString();
                r.skipWs();
                r.expect(':');
                r.skipWs();
                final int start = r.pos;
                r.readValue();
                members.put(key, text.substring(start, r.pos));
                r.skipWs();
                if (r.peek() == ',') {
                    r.pos++;
                    continue;
                }
                r.expect('}');
                break;
            }
        }
        r.skipWs();
        r.expectEnd();
        return members;
    }

    /** Quotes and escapes {@code value} as a JSON string; null becomes {@code null}. */
    static String quote(final String value) {
        if (value == null) {
            return "null";
        }
        final StringBuilder sb = new StringBuilder(value.length() + 2).append('"');
        for (int i = 0; i < value.length(); i++) {
            final char c = value.charAt(i);
            switch (c) {
                case '"':
                    sb.append("\\\"");
                    break;
                case '\\':
                    sb.append("\\\\");
                    break;
                case '\n':
                    sb.append("\\n");
                    break;
                case '\r':
                    sb.append("\\r");
                    break;
                case '\t':
                    sb.append("\\t");
                    break;
                case '\b':
                    sb.append("\\b");
                    break;
                case '\f':
                    sb.append("\\f");
                    break;
                default:
                    if (c < 0x20) {
                        sb.append(String.format("\\u%04x", (int) c));
                    } else {
                        sb.append(c);
                    }
            }
        }
        return sb.append('"').toString();
    }

    /** Writes a tree built by {@link #parse(String)} (or by hand) back to JSON. */
    static String write(final Object value) {
        final StringBuilder sb = new StringBuilder();
        write(sb, value);
        return sb.toString();
    }

    @SuppressWarnings("unchecked")
    private static void write(final StringBuilder sb, final Object value) {
        if (value == null) {
            sb.append("null");
        } else if (value instanceof String) {
            sb.append(quote((String) value));
        } else if (value instanceof Boolean || value instanceof Long || value instanceof Integer) {
            sb.append(value);
        } else if (value instanceof Number) {
            sb.append(new java.math.BigDecimal(value.toString()).toPlainString());
        } else if (value instanceof Map) {
            sb.append('{');
            boolean first = true;
            for (Map.Entry<String, Object> e : ((Map<String, Object>) value).entrySet()) {
                if (!first) {
                    sb.append(',');
                }
                first = false;
                sb.append(quote(e.getKey())).append(':');
                write(sb, e.getValue());
            }
            sb.append('}');
        } else if (value instanceof List) {
            sb.append('[');
            boolean first = true;
            for (Object o : (List<Object>) value) {
                if (!first) {
                    sb.append(',');
                }
                first = false;
                write(sb, o);
            }
            sb.append(']');
        } else {
            sb.append(quote(value.toString()));
        }
    }

    /** Recursive-descent reader over a string. */
    private static final class Reader {
        private final String s;
        private int pos;

        Reader(final String s) {
            this.s = s == null ? "" : s;
        }

        char peek() {
            return pos < s.length() ? s.charAt(pos) : '\0';
        }

        void skipWs() {
            while (pos < s.length()) {
                final char c = s.charAt(pos);
                if (c == ' ' || c == '\t' || c == '\n' || c == '\r') {
                    pos++;
                } else {
                    break;
                }
            }
        }

        void expect(final char c) {
            if (peek() != c || pos >= s.length()) {
                throw new JsonException("expected '" + c + "'", pos);
            }
            pos++;
        }

        void expectEnd() {
            if (pos != s.length()) {
                throw new JsonException("unexpected text after the JSON value", pos);
            }
        }

        Object readValue() {
            if (pos >= s.length()) {
                throw new JsonException("unexpected end of input", pos);
            }
            final char c = s.charAt(pos);
            switch (c) {
                case '{':
                    return readObject();
                case '[':
                    return readArray();
                case '"':
                    return readString();
                case 't':
                    return literal("true", Boolean.TRUE);
                case 'f':
                    return literal("false", Boolean.FALSE);
                case 'n':
                    return literal("null", null);
                default:
                    if (c == '-' || (c >= '0' && c <= '9')) {
                        return readNumber();
                    }
                    throw new JsonException("unexpected character '" + c + "'", pos);
            }
        }

        private Object literal(final String word, final Object value) {
            if (!s.startsWith(word, pos)) {
                throw new JsonException("invalid literal", pos);
            }
            pos += word.length();
            return value;
        }

        private Map<String, Object> readObject() {
            expect('{');
            final Map<String, Object> map = new LinkedHashMap<String, Object>();
            skipWs();
            if (peek() == '}') {
                pos++;
                return map;
            }
            while (true) {
                skipWs();
                final String key = readString();
                skipWs();
                expect(':');
                skipWs();
                map.put(key, readValue());
                skipWs();
                if (peek() == ',') {
                    pos++;
                    continue;
                }
                expect('}');
                return map;
            }
        }

        private List<Object> readArray() {
            expect('[');
            final List<Object> list = new ArrayList<Object>();
            skipWs();
            if (peek() == ']') {
                pos++;
                return list;
            }
            while (true) {
                skipWs();
                list.add(readValue());
                skipWs();
                if (peek() == ',') {
                    pos++;
                    continue;
                }
                expect(']');
                return list;
            }
        }

        String readString() {
            expect('"');
            final StringBuilder sb = new StringBuilder();
            while (true) {
                if (pos >= s.length()) {
                    throw new JsonException("unterminated string", pos);
                }
                final char c = s.charAt(pos++);
                if (c == '"') {
                    return sb.toString();
                }
                if (c < 0x20) {
                    throw new JsonException("control character in string", pos - 1);
                }
                if (c != '\\') {
                    sb.append(c);
                    continue;
                }
                if (pos >= s.length()) {
                    throw new JsonException("unterminated escape", pos);
                }
                final char e = s.charAt(pos++);
                switch (e) {
                    case '"':
                    case '\\':
                    case '/':
                        sb.append(e);
                        break;
                    case 'b':
                        sb.append('\b');
                        break;
                    case 'f':
                        sb.append('\f');
                        break;
                    case 'n':
                        sb.append('\n');
                        break;
                    case 'r':
                        sb.append('\r');
                        break;
                    case 't':
                        sb.append('\t');
                        break;
                    case 'u':
                        if (pos + 4 > s.length()) {
                            throw new JsonException("short \\u escape", pos);
                        }
                        try {
                            sb.append((char) Integer.parseInt(s.substring(pos, pos + 4), 16));
                        } catch (NumberFormatException nfe) {
                            throw new JsonException("bad \\u escape", pos);
                        }
                        pos += 4;
                        break;
                    default:
                        throw new JsonException("bad escape \\" + e, pos - 1);
                }
            }
        }

        private Object readNumber() {
            final int start = pos;
            if (peek() == '-') {
                pos++;
            }
            if (peek() == '0') {
                pos++;
            } else if (peek() >= '1' && peek() <= '9') {
                while (peek() >= '0' && peek() <= '9') {
                    pos++;
                }
            } else {
                throw new JsonException("invalid number", pos);
            }
            boolean integral = true;
            if (peek() == '.') {
                integral = false;
                pos++;
                final int digits = pos;
                while (peek() >= '0' && peek() <= '9') {
                    pos++;
                }
                if (pos == digits) {
                    throw new JsonException("invalid number", pos);
                }
            }
            if (peek() == 'e' || peek() == 'E') {
                integral = false;
                pos++;
                if (peek() == '+' || peek() == '-') {
                    pos++;
                }
                final int digits = pos;
                while (peek() >= '0' && peek() <= '9') {
                    pos++;
                }
                if (pos == digits) {
                    throw new JsonException("invalid number", pos);
                }
            }
            final String text = s.substring(start, pos);
            if (integral) {
                try {
                    return Long.valueOf(text);
                } catch (NumberFormatException e) {
                    return Double.valueOf(text);
                }
            }
            return Double.valueOf(text);
        }
    }
}
