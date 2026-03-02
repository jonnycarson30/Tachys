/* ============================================================
   PACR — maps.js
   Google Maps integration for Routes tab
   ============================================================ */

'use strict';

// Dark map style matching PACR theme
const DARK_MAP_STYLE = [
  { elementType: 'geometry', stylers: [{ color: '#1a1f35' }] },
  { elementType: 'labels.text.stroke', stylers: [{ color: '#1a1f35' }] },
  { elementType: 'labels.text.fill', stylers: [{ color: '#8b95b5' }] },
  { featureType: 'administrative', elementType: 'geometry', stylers: [{ color: '#2d3552' }] },
  { featureType: 'administrative.country', elementType: 'labels.text.fill', stylers: [{ color: '#9da5b5' }] },
  { featureType: 'administrative.land_parcel', stylers: [{ visibility: 'off' }] },
  { featureType: 'administrative.locality', elementType: 'labels.text.fill', stylers: [{ color: '#bbbfcc' }] },
  { featureType: 'poi', stylers: [{ visibility: 'off' }] },
  { featureType: 'poi.park', elementType: 'geometry', stylers: [{ color: '#1a2a20' }] },
  { featureType: 'poi.park', elementType: 'labels.text.fill', stylers: [{ color: '#4b7a52' }] },
  { featureType: 'road', elementType: 'geometry', stylers: [{ color: '#2d3552' }] },
  { featureType: 'road', elementType: 'geometry.stroke', stylers: [{ color: '#212a45' }] },
  { featureType: 'road', elementType: 'labels.text.fill', stylers: [{ color: '#7f8fae' }] },
  { featureType: 'road.highway', elementType: 'geometry', stylers: [{ color: '#3d4f7c' }] },
  { featureType: 'road.highway', elementType: 'geometry.stroke', stylers: [{ color: '#2e3a60' }] },
  { featureType: 'road.highway', elementType: 'labels.text.fill', stylers: [{ color: '#a5afcc' }] },
  { featureType: 'transit', stylers: [{ visibility: 'off' }] },
  { featureType: 'water', elementType: 'geometry', stylers: [{ color: '#0d1426' }] },
  { featureType: 'water', elementType: 'labels.text.fill', stylers: [{ color: '#3d4d6c' }] },
];

// UK parkrun locations (major events — not exhaustive)
const PARKRUN_LOCATIONS = [
  { name: 'Bushy Park parkrun', lat: 51.4142, lng: -0.3463 },
  { name: 'Hyde Park parkrun', lat: 51.5073, lng: -0.1657 },
  { name: 'Highbury Fields parkrun', lat: 51.5562, lng: -0.0987 },
  { name: 'Dulwich Park parkrun', lat: 51.4488, lng: -0.0837 },
  { name: 'Victoria Park parkrun', lat: 51.5362, lng: -0.0363 },
  { name: 'Parkrun Ipswich', lat: 52.0567, lng: 1.1482 },
  { name: 'Preston Park parkrun', lat: 50.8510, lng: -0.1521 },
  { name: 'Cannon Hill Park parkrun', lat: 52.4483, lng: -1.8917 },
  { name: 'Woodhouse Moor parkrun', lat: 53.8157, lng: -1.5616 },
  { name: 'Endcliffe Park parkrun', lat: 53.3782, lng: -1.5083 },
  { name: 'Harrogate parkrun', lat: 54.0035, lng: -1.5410 },
  { name: 'Glasgow Green parkrun', lat: 55.8496, lng: -4.2307 },
  { name: 'Tollcross Park parkrun', lat: 55.8510, lng: -4.2056 },
  { name: 'Phoenix Park parkrun', lat: 53.3562, lng: -6.3271 },
  { name: 'Cardiff parkrun', lat: 51.5010, lng: -3.1977 },
  { name: 'Pontypool parkrun', lat: 51.7036, lng: -3.0289 },
  { name: 'Pomphrey Hill parkrun', lat: 51.5270, lng: -3.1099 },
  { name: 'Porthcawl parkrun', lat: 51.4770, lng: -3.7097 },
  { name: 'Southampton parkrun', lat: 50.9100, lng: -1.4070 },
  { name: 'Liverpool Sefton parkrun', lat: 53.4551, lng: -3.0035 },
];

let routesMap, directionsService, directionsRenderer;
let parkrunMarkers = [];
let currentSurface = 'road';
let userLocation = null;

// ── Initialise the routes map ────────────────────────────────
window.initRoutesMap = function() {
  const mapEl = document.getElementById('map');
  if (!mapEl) return;

  routesMap = new google.maps.Map(mapEl, {
    zoom: 14,
    center: { lat: 51.5074, lng: -0.1278 },
    styles: DARK_MAP_STYLE,
    disableDefaultUI: false,
    zoomControl: true,
    mapTypeControl: false,
    streetViewControl: false,
    fullscreenControl: false,
  });

  directionsService = new google.maps.DirectionsService();
  directionsRenderer = new google.maps.DirectionsRenderer({
    map: routesMap,
    polylineOptions: {
      strokeColor: '#00d4ff',
      strokeWeight: 5,
      strokeOpacity: 0.9,
    },
    suppressMarkers: false,
  });

  // Try to get user location
  if (navigator.geolocation) {
    navigator.geolocation.getCurrentPosition(
      pos => {
        userLocation = { lat: pos.coords.latitude, lng: pos.coords.longitude };
        routesMap.setCenter(userLocation);

        // Place user marker
        new google.maps.Marker({
          map: routesMap,
          position: userLocation,
          title: 'Your location',
          icon: {
            path: google.maps.SymbolPath.CIRCLE,
            scale: 10,
            fillColor: '#00d4ff',
            fillOpacity: 1,
            strokeColor: '#0a0e1a',
            strokeWeight: 3,
          },
          zIndex: 10,
        });

        // Add parkrun pins if toggle is on
        if (document.getElementById('parkrunToggle')?.checked) {
          addParkrunPins();
        }
      },
      () => {
        addParkrunPins(); // Still add parkrun pins even without location
      }
    );
  } else {
    addParkrunPins();
  }
};

// ── Parkrun pins ─────────────────────────────────────────────
function addParkrunPins() {
  PARKRUN_LOCATIONS.forEach(loc => {
    const marker = new google.maps.Marker({
      map: routesMap,
      position: { lat: loc.lat, lng: loc.lng },
      title: loc.name,
      icon: {
        path: google.maps.SymbolPath.CIRCLE,
        scale: 7,
        fillColor: '#f59e0b',
        fillOpacity: 0.9,
        strokeColor: '#0a0e1a',
        strokeWeight: 2,
      },
    });
    const infoWindow = new google.maps.InfoWindow({
      content: `<div style="color:#0a0e1a;font-weight:700;font-size:13px;">${loc.name}</div>
                <a href="https://www.parkrun.org.uk" target="_blank" style="color:#f59e0b;font-size:12px;">parkrun.org.uk →</a>`,
    });
    marker.addListener('click', () => infoWindow.open(routesMap, marker));
    parkrunMarkers.push(marker);
  });
}

window.toggleParkrunPins = function() {
  const show = document.getElementById('parkrunToggle')?.checked;
  parkrunMarkers.forEach(m => m.setMap(show ? routesMap : null));
};

// ── Surface selection ────────────────────────────────────────
window.setSurface = function(btn) {
  document.querySelectorAll('[data-surface]').forEach(b => b.classList.remove('btn--option--active'));
  btn.classList.add('btn--option--active');
  currentSurface = btn.dataset.surface;
};

// ── Generate loop route ──────────────────────────────────────
window.generateRoute = async function() {
  if (!routesMap) return;
  const btn = document.getElementById('generateBtn');
  btn.disabled = true;
  btn.textContent = 'Generating…';

  const origin = userLocation || routesMap.getCenter();
  const targetKm = parseFloat(document.getElementById('distanceSlider')?.value || 5);
  const isLoop = document.getElementById('loopToggle')?.checked !== false;
  const avoidHighways = document.getElementById('avoidBusyToggle')?.checked;

  try {
    if (isLoop) {
      await generateLoopRoute(origin, targetKm, avoidHighways);
    } else {
      await generateOutAndBackRoute(origin, targetKm, avoidHighways);
    }
  } catch (err) {
    showToast('Could not generate route. Try a different distance.', 'error');
  } finally {
    btn.disabled = false;
    btn.textContent = 'Generate route';
  }
};

async function generateLoopRoute(origin, targetKm, avoidHighways) {
  // Calculate a rough intermediate waypoint ~targetKm/2 away in a direction
  const bearing = Math.random() * 360; // random initial direction
  const waypointDist = (targetKm / Math.PI) * 0.4; // radius of the loop
  const waypoint = offsetLocation(origin, bearing, waypointDist);
  const waypoint2 = offsetLocation(origin, (bearing + 120) % 360, waypointDist * 0.9);

  const request = {
    origin,
    destination: origin,
    waypoints: [
      { location: new google.maps.LatLng(waypoint.lat, waypoint.lng), stopover: false },
      { location: new google.maps.LatLng(waypoint2.lat, waypoint2.lng), stopover: false },
    ],
    travelMode: google.maps.TravelMode.WALKING,
    avoidHighways,
    optimizeWaypoints: false,
  };

  return new Promise((resolve, reject) => {
    directionsService.route(request, (result, status) => {
      if (status === google.maps.DirectionsStatus.OK) {
        directionsRenderer.setDirections(result);
        displayRouteInfo(result);
        resolve();
      } else {
        reject(new Error(status));
      }
    });
  });
}

async function generateOutAndBackRoute(origin, targetKm, avoidHighways) {
  const bearing = Math.random() * 360;
  const destDist = targetKm / 2;
  const dest = offsetLocation(origin, bearing, destDist);

  const request = {
    origin,
    destination: new google.maps.LatLng(dest.lat, dest.lng),
    travelMode: google.maps.TravelMode.WALKING,
    avoidHighways,
  };

  return new Promise((resolve, reject) => {
    directionsService.route(request, (result, status) => {
      if (status === google.maps.DirectionsStatus.OK) {
        directionsRenderer.setDirections(result);
        displayRouteInfo(result);
        resolve();
      } else {
        reject(new Error(status));
      }
    });
  });
}

function displayRouteInfo(result) {
  const leg = result.routes[0]?.legs[0];
  if (!leg) return;

  const distanceM = result.routes[0].legs.reduce((sum, l) => sum + l.distance.value, 0);
  const durationS = result.routes[0].legs.reduce((sum, l) => sum + l.duration.value, 0);

  const distKm = (distanceM / 1000).toFixed(1);
  const durationMin = Math.round(durationS / 60);

  const infoEl = document.getElementById('routeInfo');
  if (infoEl) {
    infoEl.style.display = 'block';
    document.getElementById('routeDistance').textContent = `${distKm} km`;
    document.getElementById('routeDuration').textContent = `~${durationMin} min walk`;
    document.getElementById('routeElevation').textContent = '—';
  }

  // Build Google Maps URL
  const route = result.routes[0];
  const start = route.legs[0].start_location;
  const mapsUrl = `https://www.google.com/maps/dir/?api=1&origin=${start.lat()},${start.lng()}&destination=${start.lat()},${start.lng()}&travelmode=walking`;
  const openBtn = document.getElementById('openInMapsBtn');
  if (openBtn) openBtn.href = mapsUrl;
}

// Offset a lat/lng by distance (km) in a compass bearing (degrees).
// Accepts both plain {lat, lng} objects and Google Maps LatLng instances.
function offsetLocation(origin, bearing, distKm) {
  const R = 6371; // Earth radius km
  const rawLat = typeof origin.lat === 'function' ? origin.lat() : origin.lat;
  const rawLng = typeof origin.lng === 'function' ? origin.lng() : origin.lng;
  const lat1 = rawLat * Math.PI / 180;
  const lng1 = rawLng * Math.PI / 180;
  const b = bearing * Math.PI / 180;
  const d = distKm / R;

  const lat2 = Math.asin(
    Math.sin(lat1) * Math.cos(d) + Math.cos(lat1) * Math.sin(d) * Math.cos(b)
  );
  const lng2 = lng1 + Math.atan2(
    Math.sin(b) * Math.sin(d) * Math.cos(lat1),
    Math.cos(d) - Math.sin(lat1) * Math.sin(lat2)
  );

  return {
    lat: lat2 * 180 / Math.PI,
    lng: lng2 * 180 / Math.PI,
  };
}
