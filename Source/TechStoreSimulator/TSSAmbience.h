#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TSSAmbience.generated.h"

class UAudioComponent;

/**
 * Background sound for the town: a suburb with birds by day, crickets and distant traffic at night, and a quiet room tone
 * inside the shop (and its stockroom), where the outdoor sound drops to a murmur. Day and night cross-fade with the
 * day/night cycle; indoors and outdoors cross-fade as the player walks through the door.
 * Spawned by the town subsystem (`-TSSNoAmbience` skips it). The sounds come from the Essential Ambience SFX pack
 * (/Game/Essential_Ambience_SK); without the pack this stays silent.
 */
UCLASS()
class ATSSAmbience : public AActor
{
	GENERATED_BODY()

public:
	ATSSAmbience();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** True when the ambience sounds were found (the pack is in the project). */
	bool HasSounds() const { return bHasSounds; }
	/** Smoothed 0 (outdoors) .. 1 (inside the shop), and 0 (day) .. 1 (night). */
	float GetIndoor() const { return Indoor; }
	float GetNight() const { return Night; }
	/** Is this point inside the shop or its stockroom (for the current size and upgrades)? */
	static bool IsInsideShop(const UWorld* World, const FVector& Point);

private:
	UAudioComponent* Layer(const TCHAR* Name);

	UPROPERTY() TObjectPtr<UAudioComponent> DayBed;
	UPROPERTY() TObjectPtr<UAudioComponent> DayBirds;
	UPROPERTY() TObjectPtr<UAudioComponent> NightBed;
	UPROPERTY() TObjectPtr<UAudioComponent> RoomTone;
	/** Sounds placed in the map that only belong to the day (actors tagged TSSDaySound, e.g. the roadworks): muted at night. */
	TArray<TWeakObjectPtr<UAudioComponent>> DaySounds;
	float Indoor = 0.f;
	float Night = 0.f;
	bool bHasSounds = false;
};
