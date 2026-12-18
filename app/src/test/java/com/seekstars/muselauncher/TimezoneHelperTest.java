package com.seekstars.muselauncher;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

import java.util.List;

public class TimezoneHelperTest {

    @Test
    public void normalizeAcceptsBlankAndValidIanaZones() {
        assertEquals("", TimezoneHelper.normalize("  "));
        assertEquals("Asia/Kolkata", TimezoneHelper.normalize(" Asia/Kolkata "));
        assertEquals("UTC", TimezoneHelper.normalize("UTC"));
    }

    @Test(expected = IllegalArgumentException.class)
    public void normalizeRejectsUnknownZone() {
        TimezoneHelper.normalize("Mars/Olympus_Mons");
    }

    @Test
    public void availableTimezonesContainsFullIanaCatalog() {
        List<String> zones = TimezoneHelper.availableTimezones();
        assertTrue(zones.size() > 400);
        assertTrue(zones.contains("Asia/Kolkata"));
        assertTrue(zones.contains("America/Los_Angeles"));
        assertTrue(zones.contains("UTC"));
    }

    @Test
    public void documentStartScriptAppliesOnlyDefaultTimezoneAndDateGetters() {
        String script = TimezoneHelper.buildDocumentStartScript("Asia/Kolkata");
        assertTrue(script.contains("Asia/Kolkata"));
        assertTrue(script.contains("Intl.DateTimeFormat"));
        assertTrue(script.contains("getTimezoneOffset"));
        assertTrue(script.contains("getHours"));
        assertTrue(script.contains("if(!opts.timeZone)opts.timeZone=__museZone"));
    }

    @Test
    public void invalidTimezoneBuildsNoScript() {
        assertEquals("", TimezoneHelper.buildDocumentStartScript("not/a-zone"));
    }
}
