package com.seekstars.muselauncher;

import android.net.Uri;

import androidx.webkit.WebViewCompat;
import androidx.webkit.WebViewFeature;

import org.json.JSONObject;

import java.time.DateTimeException;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.LinkedHashSet;
import java.util.Set;

/** Per-account browser time-zone validation and JavaScript override helpers. */
public final class TimezoneHelper {

    private TimezoneHelper() {
    }

    /** Empty means use the device time zone. Non-empty values must be valid Java/IANA zone IDs. */
    public static String normalize(String timezone) {
        String value = timezone == null ? "" : timezone.trim();
        if (value.isEmpty()) return "";
        try {
            ZoneId.of(value);
            return value;
        } catch (DateTimeException e) {
            throw new IllegalArgumentException("Invalid time zone: " + value);
        }
    }

    public static boolean isSupported() {
        return WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT);
    }

    /** Full time-zone database list for the searchable account settings selector. */
    public static List<String> availableTimezones() {
        List<String> zones = new ArrayList<>(ZoneId.getAvailableZoneIds());
        if (!zones.contains("UTC")) zones.add("UTC");
        Collections.sort(zones);
        return zones;
    }

    /**
     * Build an early page script that makes JS default date/time APIs use the selected zone.
     * Explicit timeZone options supplied by a page are left unchanged.
     */
    public static String buildDocumentStartScript(String timezone) {
        final String zone;
        try {
            zone = normalize(timezone);
        } catch (IllegalArgumentException e) {
            return "";
        }
        if (zone.isEmpty()) return "";
        String zoneLiteral = JSONObject.quote(zone);
        return "(function(){'use strict';"
                + "var __museZone=" + zoneLiteral + ";"
                + "try{"
                + "var __NativeDTF=Intl.DateTimeFormat;"
                + "var __ForcedDTF=new Proxy(__NativeDTF,{"
                + "construct:function(target,args){var opts=Object.assign({},args[1]||{});"
                + "if(!opts.timeZone)opts.timeZone=__museZone;"
                + "return Reflect.construct(target,[args[0],opts],target);},"
                + "apply:function(target,thisArg,args){var opts=Object.assign({},args[1]||{});"
                + "if(!opts.timeZone)opts.timeZone=__museZone;"
                + "return Reflect.apply(target,thisArg,[args[0],opts]);}});"
                + "Intl.DateTimeFormat=__ForcedDTF;"
                + "var __dateFns=['toLocaleString','toLocaleDateString','toLocaleTimeString'];"
                + "__dateFns.forEach(function(name){var original=Date.prototype[name];"
                + "Date.prototype[name]=function(locale,options){var opts=Object.assign({},options||{});"
                + "if(!opts.timeZone)opts.timeZone=__museZone;return original.call(this,locale,opts);};});"
                + "var __partsFmt=new __NativeDTF('en-US-u-ca-gregory-nu-latn',{timeZone:__museZone,"
                + "year:'numeric',month:'numeric',day:'numeric',weekday:'short',hour:'2-digit',"
                + "minute:'2-digit',second:'2-digit',hourCycle:'h23'});"
                + "var __parts=function(date){var out={};__partsFmt.formatToParts(date).forEach(function(p){"
                + "if(p.type!=='literal')out[p.type]=p.value;});return out;};"
                + "var __define=function(name,fn){Object.defineProperty(Date.prototype,name,{value:fn,configurable:true,writable:true});};"
                + "__define('getFullYear',function(){return Number(__parts(this).year);});"
                + "__define('getMonth',function(){return Number(__parts(this).month)-1;});"
                + "__define('getDate',function(){return Number(__parts(this).day);});"
                + "__define('getDay',function(){var p=__parts(this);return new Date(Date.UTC(Number(p.year),Number(p.month)-1,Number(p.day))).getUTCDay();});"
                + "__define('getHours',function(){return Number(__parts(this).hour)%24;});"
                + "__define('getMinutes',function(){return Number(__parts(this).minute);});"
                + "__define('getSeconds',function(){return Number(__parts(this).second);});"
                + "__define('getTimezoneOffset',function(){var p=__parts(this);var localUtc=Date.UTC(Number(p.year),Number(p.month)-1,Number(p.day),Number(p.hour)%24,Number(p.minute),Number(p.second),this.getUTCMilliseconds());return (this.getTime()-localUtc)/60000;});"
                + "var __strFmt=new __NativeDTF('en-US',{timeZone:__museZone,weekday:'short',year:'numeric',month:'short',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit',timeZoneName:'short'});"
                + "__define('toString',function(){return isNaN(this.getTime())?'Invalid Date':__strFmt.format(this);});"
                + "}catch(__e){}})();";
    }

    /** The script runs on Muse pages and the configured custom home origin. */
    public static Set<String> allowedOriginRules(String customUrl) {
        Set<String> origins = new LinkedHashSet<>();
        origins.add("https://muse.ai");
        origins.add("https://*.muse.ai");
        if (customUrl != null && !customUrl.trim().isEmpty()) {
            Uri uri = Uri.parse(customUrl.trim());
            String scheme = uri.getScheme();
            String host = uri.getHost();
            if (scheme != null && host != null && ("http".equalsIgnoreCase(scheme)
                    || "https".equalsIgnoreCase(scheme))) {
                String origin = scheme.toLowerCase() + "://" + host.toLowerCase();
                if (uri.getPort() > 0) origin += ":" + uri.getPort();
                origins.add(origin);
            }
        }
        return origins;
    }
}
