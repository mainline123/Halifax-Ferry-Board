
import csv
import io
import json
import urllib.request
import zipfile
from datetime import datetime, timezone

GTFS_URL = "https://gtfs.halifax.ca/static/google_transit.zip"
GPS_URL = "https://gtfs.halifax.ca/realtime/Vehicle/VehiclePositions.pb"


def download(url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "HalifaxFerryGPS-Test/1.0"},
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        return response.read()


def read_csv(archive, filename):
    with archive.open(filename) as file:
        return list(
            csv.DictReader(
                io.TextIOWrapper(file, encoding="utf-8-sig")
            )
        )


def main():
    from google.transit import gtfs_realtime_pb2

    print("HALIFAX FERRY GPS TEST")
    print("UTC:", datetime.now(timezone.utc).isoformat())

    static_data = download(GTFS_URL)

    with zipfile.ZipFile(io.BytesIO(static_data)) as archive:
        routes = read_csv(archive, "routes.txt")
        trips = read_csv(archive, "trips.txt")

    ferry_routes = {
        row["route_id"]: row.get("route_short_name", "")
        for row in routes
        if row.get("route_short_name") in ("FerD", "FerW")
    }

    ferry_trips = {
        row["trip_id"]: row
        for row in trips
        if row.get("route_id") in ferry_routes
    }

    print("Ferry routes:", ferry_routes)
    print("Ferry trips in static feed:", len(ferry_trips))

    gps_data = download(GPS_URL)

    feed = gtfs_realtime_pb2.FeedMessage()
    feed.ParseFromString(gps_data)

    print("Total GPS entities:", len(feed.entity))

    matches = []
    missing_route = 0
    missing_trip = 0

    for entity in feed.entity:
        if not entity.HasField("vehicle"):
            continue

        vehicle = entity.vehicle
        trip = vehicle.trip

        route_id = trip.route_id if trip.HasField("route_id") else ""
        trip_id = trip.trip_id if trip.HasField("trip_id") else ""

        if not route_id:
            missing_route += 1
        if not trip_id:
            missing_trip += 1

        is_ferry = (
            route_id in ferry_routes
            or trip_id in ferry_trips
        )

        if not is_ferry:
            continue

        result = {
            "vehicle_id": vehicle.vehicle.id,
            "route_id": route_id,
            "trip_id": trip_id,
            "latitude": None,
            "longitude": None,
            "timestamp": vehicle.timestamp,
        }

        if vehicle.HasField("position"):
            result["latitude"] = vehicle.position.latitude
            result["longitude"] = vehicle.position.longitude

        matches.append(result)

    print("GPS records missing route ID:", missing_route)
    print("GPS records missing trip ID:", missing_trip)
    print("FERRY GPS MATCHES:", len(matches))
    print(json.dumps(matches, indent=2))

    if not matches:
        print(
            "RESULT: No ferry GPS records identified "
            "using static ferry route/trip IDs."
        )
        print(
            "This does not prove ferries have no GPS; "
            "the feed may omit them or use different IDs."
        )
    else:
        print("RESULT: Ferry GPS candidates found.")


if __name__ == "__main__":
    main()
